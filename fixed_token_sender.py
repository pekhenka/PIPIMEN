#!/usr/bin/env python3
"""
Исправленный скрипт для отправки токенов в Solana
Устраняет ошибку InvalidAccountData
"""

import asyncio
import json
from typing import List, Optional
from solders.pubkey import Pubkey
from solders.keypair import Keypair
from solders.transaction import Transaction
from solders.message import MessageV0
from solders.instruction import Instruction
from solana.rpc.async_api import AsyncClient
from solana.rpc.types import TokenAccountOpts
from spl.token.instructions import (
    transfer_checked,
    create_associated_token_account,
    get_associated_token_address,
)
from spl.token.constants import TOKEN_PROGRAM_ID, ASSOCIATED_TOKEN_PROGRAM_ID
from solana.rpc.commitment import Confirmed

class TokenSender:
    def __init__(self, rpc_url: str, private_key: str):
        self.client = AsyncClient(rpc_url)
        
        # Парсим приватный ключ
        if private_key.startswith('[') and private_key.endswith(']'):
            # JSON формат
            key_data = json.loads(private_key)
            self.keypair = Keypair.from_bytes(bytes(key_data))
        else:
            # Base58 формат
            self.keypair = Keypair.from_base58_string(private_key)
    
    async def get_or_create_token_account(self, owner: Pubkey, mint: Pubkey) -> tuple[Pubkey, bool]:
        """Получает или создает associated token account"""
        ata = get_associated_token_address(owner, mint)
        
        # Проверяем, существует ли account
        account_info = await self.client.get_account_info(ata)
        
        if account_info.value is None:
            print(f"⚠️  Token account {ata} не существует, создаем...")
            return ata, True  # Нужно создать
        
        return ata, False  # Уже существует
    
    async def send_tokens_batch(
        self,
        mint_address: str,
        recipients: List[str],
        amount_per_recipient: int,
        decimals: int
    ) -> dict:
        """Отправляет токены батчем с правильной обработкой token accounts"""
        
        try:
            mint_pubkey = Pubkey.from_string(mint_address)
            sender_pubkey = self.keypair.pubkey()
            
            print(f"🚀 Начинаем отправку токенов...")
            print(f"Отправитель: {sender_pubkey}")
            print(f"Mint: {mint_address}")
            print(f"Количество получателей: {len(recipients)}")
            print(f"Сумма на каждого: {amount_per_recipient / (10 ** decimals)} токенов")
            
            # Получаем token account отправителя
            sender_ata = get_associated_token_address(sender_pubkey, mint_pubkey)
            print(f"Token account отправителя: {sender_ata}")
            
            # Проверяем баланс отправителя
            sender_account_info = await self.client.get_account_info(sender_ata)
            if sender_account_info.value is None:
                return {"error": "Token account отправителя не найден"}
            
            # Создаем список инструкций
            instructions = []
            
            successful_transfers = 0
            
            for recipient_address in recipients:
                try:
                    recipient_pubkey = Pubkey.from_string(recipient_address)
                    
                    # Получаем или создаем token account получателя
                    recipient_ata, needs_creation = await self.get_or_create_token_account(
                        recipient_pubkey, mint_pubkey
                    )
                    
                    # Если нужно создать account, добавляем инструкцию
                    if needs_creation:
                        create_ata_ix = create_associated_token_account(
                            payer=sender_pubkey,
                            owner=recipient_pubkey,
                            mint=mint_pubkey,
                            token_program_id=TOKEN_PROGRAM_ID,
                            associated_token_program_id=ASSOCIATED_TOKEN_PROGRAM_ID
                        )
                        instructions.append(create_ata_ix)
                        print(f"   Добавлена инструкция создания ATA для {recipient_address}")
                    
                    # Добавляем инструкцию transfer_checked
                    transfer_ix = transfer_checked(
                        source=sender_ata,
                        mint=mint_pubkey,
                        dest=recipient_ata,
                        owner=sender_pubkey,
                        amount=amount_per_recipient,
                        decimals=decimals,
                        program_id=TOKEN_PROGRAM_ID
                    )
                    instructions.append(transfer_ix)
                    
                    print(f"   ✅ Добавлен перевод для {recipient_address}")
                    successful_transfers += 1
                    
                except Exception as e:
                    print(f"   ❌ Ошибка при подготовке перевода для {recipient_address}: {e}")
            
            if successful_transfers == 0:
                return {"error": "Не удалось подготовить ни одного перевода"}
            
            # Получаем recent blockhash
            recent_blockhash = await self.client.get_latest_blockhash()
            
            # Создаем сообщение
            message = MessageV0.try_compile(
                payer=sender_pubkey,
                instructions=instructions,
                address_lookup_table_accounts=[],
                recent_blockhash=recent_blockhash.value.blockhash,
            )
            
            # Создаем транзакцию
            transaction = Transaction.new_unsigned(message)
            transaction.sign([self.keypair], recent_blockhash.value.blockhash)
            
            print(f"\n📤 Отправляем транзакцию с {successful_transfers} переводами...")
            
            # Отправляем транзакцию
            result = await self.client.send_transaction(
                transaction,
                opts={"skip_confirmation": False, "preflight_commitment": Confirmed}
            )
            
            if result.value:
                print(f"✅ Транзакция отправлена: {result.value}")
                
                # Ждем подтверждения
                confirmation = await self.client.confirm_transaction(
                    result.value, commitment=Confirmed
                )
                
                if confirmation.value[0].err is None:
                    print(f"✅ Транзакция подтверждена!")
                    return {
                        "success": True,
                        "signature": str(result.value),
                        "successful_transfers": successful_transfers
                    }
                else:
                    error_msg = confirmation.value[0].err
                    print(f"❌ Транзакция отклонена: {error_msg}")
                    return {
                        "error": f"Транзакция отклонена: {error_msg}",
                        "signature": str(result.value)
                    }
            else:
                return {"error": "Не удалось отправить транзакцию"}
                
        except Exception as e:
            print(f"❌ Критическая ошибка: {e}")
            import traceback
            traceback.print_exc()
            return {"error": str(e)}
    
    async def close(self):
        """Закрывает соединение с RPC"""
        await self.client.close()

async def main():
    """Основная функция для тестирования"""
    
    # Параметры из вашего сообщения
    RPC_URL = "https://api.mainnet-beta.solana.com"
    MINT_ADDRESS = "6FtbGaqgZzti1TxJksBV4PSya5of9VqA9vJNDxPwbonk"
    DECIMALS = 6
    AMOUNT_PER_RECIPIENT = 50 * (10 ** DECIMALS)  # 50 токенов
    
    # Здесь нужно будет ввести ваш приватный ключ
    private_key = input("Введите приватный ключ (base58 или JSON): ").strip()
    
    # Адреса получателей
    recipients = []
    print("\nВведите адреса получателей (по одному на строку, пустая строка для завершения):")
    while True:
        recipient = input("Адрес получателя: ").strip()
        if not recipient:
            break
        recipients.append(recipient)
    
    if not recipients:
        print("❌ Не указаны получатели!")
        return
    
    print(f"\n📋 Параметры отправки:")
    print(f"RPC URL: {RPC_URL}")
    print(f"Mint: {MINT_ADDRESS}")
    print(f"Decimals: {DECIMALS}")
    print(f"Сумма на каждого: {AMOUNT_PER_RECIPIENT / (10 ** DECIMALS)} токенов")
    print(f"Получателей: {len(recipients)}")
    print(f"Всего токенов: {len(recipients) * AMOUNT_PER_RECIPIENT / (10 ** DECIMALS)}")
    
    confirm = input("\nПодтвердить отправку? [yes/NO]: ").strip().lower()
    if confirm != 'yes':
        print("Отправка отменена.")
        return
    
    # Создаем отправителя и выполняем отправку
    sender = TokenSender(RPC_URL, private_key)
    
    try:
        result = await sender.send_tokens_batch(
            MINT_ADDRESS,
            recipients,
            AMOUNT_PER_RECIPIENT,
            DECIMALS
        )
        
        print("\n" + "="*50)
        if result.get("success"):
            print(f"🎉 УСПЕХ! Отправлено {result['successful_transfers']} переводов")
            print(f"Подпись транзакции: {result['signature']}")
        else:
            print(f"❌ ОШИБКА: {result.get('error', 'Неизвестная ошибка')}")
            
    finally:
        await sender.close()

if __name__ == "__main__":
    asyncio.run(main())