#!/usr/bin/env python3
"""
Исправленный скрипт для отправки SPL токенов на Solana
Решает проблему InvalidAccountData путем правильного создания Associated Token Accounts
"""

import asyncio
import json
import base58
from solana.rpc.async_api import AsyncClient
from solana.rpc.commitment import Confirmed
from solders.pubkey import Pubkey
from solders.keypair import Keypair
from solders.transaction import Transaction
from spl.token.async_client import AsyncToken
from spl.token.constants import TOKEN_PROGRAM_ID, ASSOCIATED_TOKEN_PROGRAM_ID
from spl.token.instructions import (
    transfer_checked, 
    TransferCheckedParams,
    create_associated_token_account,
    CreateAssociatedTokenAccountParams,
    get_associated_token_address
)

class FixedTokenSender:
    def __init__(self, rpc_url: str, private_key: str):
        self.client = AsyncClient(rpc_url)
        
        # Поддержка разных форматов приватного ключа
        if isinstance(private_key, str):
            try:
                # Пробуем base58
                key_bytes = base58.b58decode(private_key)
                if len(key_bytes) == 64:
                    self.keypair = Keypair.from_bytes(key_bytes)
                else:
                    raise ValueError("Invalid key length")
            except:
                try:
                    # Пробуем JSON массив
                    key_data = json.loads(private_key)
                    if isinstance(key_data, list) and len(key_data) == 64:
                        self.keypair = Keypair.from_bytes(bytes(key_data))
                    else:
                        raise ValueError("Invalid JSON key format")
                except:
                    raise ValueError("Неподдерживаемый формат приватного ключа")
    
    async def send_tokens_batch(self, mint_address: str, recipients: list, amount_per_recipient: int, decimals: int = 6):
        """
        Отправляет токены батчами с правильным созданием Associated Token Accounts
        
        Args:
            mint_address: Адрес mint токена
            recipients: Список адресов получателей
            amount_per_recipient: Количество токенов на каждого получателя (в минимальных единицах)
            decimals: Количество десятичных знаков токена
        """
        
        try:
            mint_pubkey = Pubkey.from_string(mint_address)
            sender_pubkey = self.keypair.pubkey()
            
            print(f"🚀 Начинаем отправку токенов...")
            print(f"Отправитель: {sender_pubkey}")
            print(f"Mint: {mint_address}")
            print(f"Получателей: {len(recipients)}")
            print(f"Сумма на адрес: {amount_per_recipient / (10 ** decimals)} токенов")
            
            # Получаем Associated Token Account отправителя
            sender_ata = get_associated_token_address(sender_pubkey, mint_pubkey)
            print(f"Token account отправителя: {sender_ata}")
            
            # Проверяем баланс отправителя
            try:
                sender_balance = await self.client.get_token_account_balance(sender_ata)
                current_balance = int(sender_balance.value.amount)
                print(f"Текущий баланс: {current_balance / (10 ** decimals)} токенов")
                
                total_needed = amount_per_recipient * len(recipients)
                if current_balance < total_needed:
                    print(f"❌ Недостаточно токенов! Нужно: {total_needed / (10 ** decimals)}, есть: {current_balance / (10 ** decimals)}")
                    return False
                    
            except Exception as e:
                print(f"❌ Ошибка при проверке баланса: {e}")
                return False
            
            successful_transfers = 0
            
            # Обрабатываем каждого получателя
            for i, recipient_address in enumerate(recipients):
                try:
                    print(f"\n📤 Обрабатываем получателя {i+1}/{len(recipients)}: {recipient_address}")
                    
                    recipient_pubkey = Pubkey.from_string(recipient_address)
                    recipient_ata = get_associated_token_address(recipient_pubkey, mint_pubkey)
                    
                    print(f"   Associated Token Account получателя: {recipient_ata}")
                    
                    # Создаем транзакцию
                    transaction = Transaction()
                    
                    # Проверяем, существует ли Associated Token Account получателя
                    recipient_ata_info = await self.client.get_account_info(recipient_ata)
                    
                    if recipient_ata_info.value is None:
                        print("   ⚠️ Associated Token Account получателя не существует, создаем...")
                        
                        # Добавляем инструкцию создания Associated Token Account
                        create_ata_ix = create_associated_token_account(
                            CreateAssociatedTokenAccountParams(
                                payer=sender_pubkey,
                                associated_token_account=recipient_ata,
                                owner=recipient_pubkey,
                                mint=mint_pubkey,
                                token_program_id=TOKEN_PROGRAM_ID,
                                associated_token_program_id=ASSOCIATED_TOKEN_PROGRAM_ID
                            )
                        )
                        transaction.add(create_ata_ix)
                        print("   ✅ Добавлена инструкция создания ATA")
                    else:
                        print("   ✅ Associated Token Account получателя уже существует")
                    
                    # Добавляем инструкцию перевода
                    transfer_ix = transfer_checked(
                        TransferCheckedParams(
                            program_id=TOKEN_PROGRAM_ID,
                            source=sender_ata,
                            mint=mint_pubkey,
                            dest=recipient_ata,
                            owner=sender_pubkey,
                            amount=amount_per_recipient,
                            decimals=decimals
                        )
                    )
                    transaction.add(transfer_ix)
                    
                    # Получаем recent blockhash
                    recent_blockhash = await self.client.get_latest_blockhash()
                    transaction.recent_blockhash = recent_blockhash.value.blockhash
                    
                    # Подписываем транзакцию
                    transaction.sign(self.keypair)
                    
                    # Отправляем транзакцию
                    print("   📡 Отправляем транзакцию...")
                    
                    # Сначала симулируем транзакцию
                    simulation = await self.client.simulate_transaction(transaction)
                    if simulation.value.err:
                        print(f"   ❌ Ошибка симуляции: {simulation.value.err}")
                        print(f"   Логи: {simulation.value.logs}")
                        continue
                    
                    # Отправляем реальную транзакцию
                    signature = await self.client.send_transaction(
                        transaction,
                        opts={"skip_preflight": False, "preflight_commitment": Confirmed}
                    )
                    
                    print(f"   ✅ Транзакция отправлена: {signature.value}")
                    
                    # Ждем подтверждения
                    confirmation = await self.client.confirm_transaction(signature.value, commitment=Confirmed)
                    if confirmation.value[0].err:
                        print(f"   ❌ Транзакция не подтверждена: {confirmation.value[0].err}")
                    else:
                        print(f"   ✅ Транзакция подтверждена!")
                        successful_transfers += 1
                    
                except Exception as e:
                    print(f"   ❌ Ошибка при отправке получателю {recipient_address}: {e}")
                    continue
            
            print(f"\n🎉 Готово! Успешно обработано: {successful_transfers}/{len(recipients)}")
            return successful_transfers == len(recipients)
            
        except Exception as e:
            print(f"❌ Общая ошибка: {e}")
            return False
        
        finally:
            await self.client.close()

async def main():
    """Основная функция для тестирования"""
    
    # Ваши данные (замените на реальные)
    RPC_URL = "https://api.mainnet-beta.solana.com"
    
    # ВНИМАНИЕ: Замените на ваш реальный приватный ключ
    PRIVATE_KEY = "YOUR_PRIVATE_KEY_HERE"  # base58 или JSON формат
    
    MINT_ADDRESS = "6FtbGaqgZzti1TxJksBV4PSya5of9VqA9vJNDxPwbonk"
    DECIMALS = 6
    
    # Список получателей (замените на реальные адреса)
    RECIPIENTS = [
        "RECIPIENT_ADDRESS_1",
        "RECIPIENT_ADDRESS_2",
        # Добавьте больше адресов по необходимости
    ]
    
    # Количество токенов на каждого получателя (в минимальных единицах)
    AMOUNT_PER_RECIPIENT = 50 * (10 ** DECIMALS)  # 50 токенов
    
    if PRIVATE_KEY == "YOUR_PRIVATE_KEY_HERE":
        print("❌ Пожалуйста, укажите ваш приватный ключ в переменной PRIVATE_KEY")
        return
    
    if "RECIPIENT_ADDRESS" in str(RECIPIENTS):
        print("❌ Пожалуйста, укажите реальные адреса получателей в списке RECIPIENTS")
        return
    
    sender = FixedTokenSender(RPC_URL, PRIVATE_KEY)
    
    success = await sender.send_tokens_batch(
        mint_address=MINT_ADDRESS,
        recipients=RECIPIENTS,
        amount_per_recipient=AMOUNT_PER_RECIPIENT,
        decimals=DECIMALS
    )
    
    if success:
        print("✅ Все токены успешно отправлены!")
    else:
        print("❌ Некоторые токены не были отправлены")

if __name__ == "__main__":
    print("🔧 Исправленный отправитель SPL токенов")
    print("Этот скрипт решает проблему InvalidAccountData")
    print("=" * 50)
    
    # Запускаем диагностику сначала
    print("Сначала запустите diagnose_token_issue.py для диагностики")
    print("Затем обновите данные в этом файле и запустите его")
    
    # asyncio.run(main())