#!/usr/bin/env python3
"""
Упрощенный скрипт для отправки токенов в Solana
Решает проблему InvalidAccountData путем создания token accounts получателей
"""

import asyncio
import json
from solders.pubkey import Pubkey
from solders.keypair import Keypair
from solders.transaction import Transaction
from solders.message import MessageV0
from solana.rpc.async_api import AsyncClient
from spl.token.instructions import (
    transfer_checked,
    create_associated_token_account,
    get_associated_token_address,
)
from spl.token.constants import TOKEN_PROGRAM_ID, ASSOCIATED_TOKEN_PROGRAM_ID
from solana.rpc.commitment import Confirmed

# Константы из вашего случая
RPC_URL = "https://api.mainnet-beta.solana.com"
SENDER_ADDRESS = "AXrgD3JsogdmGE38xv79adQ71oF1MgVNLwRPoPNcBh6q"
MINT_ADDRESS = "6FtbGaqgZzti1TxJksBV4PSya5of9VqA9vJNDxPwbonk"
SENDER_TOKEN_ACCOUNT = "8i53MVfkoXooSrhbGoqAn5aduccx48A5rSP22J1Fowuw"
DECIMALS = 6

async def send_tokens_fixed(private_key: str, recipient_address: str, amount_tokens: float):
    """
    Отправляет токены с правильной обработкой token accounts
    """
    client = AsyncClient(RPC_URL)
    
    try:
        # Парсим приватный ключ
        if private_key.startswith('[') and private_key.endswith(']'):
            key_data = json.loads(private_key)
            keypair = Keypair.from_bytes(bytes(key_data))
        else:
            keypair = Keypair.from_base58_string(private_key)
        
        sender_pubkey = keypair.pubkey()
        recipient_pubkey = Pubkey.from_string(recipient_address)
        mint_pubkey = Pubkey.from_string(MINT_ADDRESS)
        
        print(f"🚀 Отправка {amount_tokens} токенов")
        print(f"От: {sender_pubkey}")
        print(f"Кому: {recipient_pubkey}")
        print(f"Mint: {mint_pubkey}")
        
        # Получаем token accounts
        sender_ata = get_associated_token_address(sender_pubkey, mint_pubkey)
        recipient_ata = get_associated_token_address(recipient_pubkey, mint_pubkey)
        
        print(f"Sender ATA: {sender_ata}")
        print(f"Recipient ATA: {recipient_ata}")
        
        # Проверяем, существует ли token account получателя
        recipient_account_info = await client.get_account_info(recipient_ata)
        needs_creation = recipient_account_info.value is None
        
        if needs_creation:
            print("⚠️  Token account получателя не существует, создаем...")
        else:
            print("✅ Token account получателя уже существует")
        
        # Создаем инструкции
        instructions = []
        
        # 1. Создаем token account получателя если нужно
        if needs_creation:
            create_ata_ix = create_associated_token_account(
                payer=sender_pubkey,
                owner=recipient_pubkey,
                mint=mint_pubkey,
                token_program_id=TOKEN_PROGRAM_ID,
                associated_token_program_id=ASSOCIATED_TOKEN_PROGRAM_ID
            )
            instructions.append(create_ata_ix)
            print("✅ Добавлена инструкция создания ATA")
        
        # 2. Переводим токены
        amount_raw = int(amount_tokens * (10 ** DECIMALS))
        transfer_ix = transfer_checked(
            source=sender_ata,
            mint=mint_pubkey,
            dest=recipient_ata,
            owner=sender_pubkey,
            amount=amount_raw,
            decimals=DECIMALS,
            program_id=TOKEN_PROGRAM_ID
        )
        instructions.append(transfer_ix)
        print(f"✅ Добавлена инструкция перевода {amount_tokens} токенов")
        
        # Получаем blockhash
        recent_blockhash = await client.get_latest_blockhash()
        
        # Создаем транзакцию
        message = MessageV0.try_compile(
            payer=sender_pubkey,
            instructions=instructions,
            address_lookup_table_accounts=[],
            recent_blockhash=recent_blockhash.value.blockhash,
        )
        
        transaction = Transaction.new_unsigned(message)
        transaction.sign([keypair], recent_blockhash.value.blockhash)
        
        print("\n📤 Отправляем транзакцию...")
        
        # Отправляем транзакцию
        result = await client.send_transaction(
            transaction,
            opts={"skip_confirmation": False, "preflight_commitment": Confirmed}
        )
        
        if result.value:
            print(f"✅ Транзакция отправлена: {result.value}")
            
            # Ждем подтверждения
            print("⏳ Ждем подтверждения...")
            confirmation = await client.confirm_transaction(
                result.value, commitment=Confirmed
            )
            
            if confirmation.value[0].err is None:
                print(f"🎉 УСПЕХ! Транзакция подтверждена!")
                print(f"Подпись: {result.value}")
                return True
            else:
                error_msg = confirmation.value[0].err
                print(f"❌ Транзакция отклонена: {error_msg}")
                return False
        else:
            print("❌ Не удалось отправить транзакцию")
            return False
            
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    finally:
        await client.close()

async def main():
    """Основная функция"""
    print("🔧 Исправленный отправитель токенов Solana")
    print("=" * 50)
    
    # Вводим данные
    private_key = input("Введите приватный ключ (base58 или JSON): ").strip()
    recipient = input("Введите адрес получателя: ").strip()
    amount = float(input("Введите количество токенов для отправки: ").strip())
    
    print(f"\n📋 Параметры:")
    print(f"RPC: {RPC_URL}")
    print(f"Mint: {MINT_ADDRESS}")
    print(f"Получатель: {recipient}")
    print(f"Сумма: {amount} токенов")
    
    confirm = input("\nПодтвердить отправку? [yes/NO]: ").strip().lower()
    if confirm != 'yes':
        print("Отправка отменена.")
        return
    
    # Отправляем токены
    success = await send_tokens_fixed(private_key, recipient, amount)
    
    if success:
        print("\n🎉 Токены успешно отправлены!")
    else:
        print("\n❌ Не удалось отправить токены")

if __name__ == "__main__":
    asyncio.run(main())