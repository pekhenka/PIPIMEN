#!/usr/bin/env python3
"""
РАБОЧИЙ ПРИМЕР: Правильная отправка SPL токенов
Решает проблему InvalidAccountData путем создания Associated Token Accounts
"""

import asyncio
import json
import base58
from solana.rpc.async_api import AsyncClient
from solana.rpc.commitment import Confirmed
from solders.pubkey import Pubkey
from solders.keypair import Keypair
from solders.transaction import Transaction
from spl.token.constants import TOKEN_PROGRAM_ID, ASSOCIATED_TOKEN_PROGRAM_ID
from spl.token.instructions import (
    transfer_checked,
    TransferCheckedParams,
    create_associated_token_account,
    get_associated_token_address
)

async def send_tokens_correctly(
    rpc_url: str,
    private_key_base58: str,
    mint_address: str,
    recipient_address: str,
    amount: int,
    decimals: int = 6
):
    """
    Правильно отправляет SPL токены с созданием ATA
    
    Args:
        rpc_url: RPC URL Solana
        private_key_base58: Приватный ключ отправителя в base58
        mint_address: Адрес mint токена
        recipient_address: Адрес получателя
        amount: Количество токенов в минимальных единицах
        decimals: Количество десятичных знаков
    """
    
    client = AsyncClient(rpc_url)
    
    try:
        # 1. Инициализируем ключи и адреса
        print("🔑 Инициализация...")
        
        # Декодируем приватный ключ
        private_key_bytes = base58.b58decode(private_key_base58)
        sender_keypair = Keypair.from_bytes(private_key_bytes)
        sender_pubkey = sender_keypair.pubkey()
        
        # Создаем публичные ключи
        mint_pubkey = Pubkey.from_string(mint_address)
        recipient_pubkey = Pubkey.from_string(recipient_address)
        
        print(f"Отправитель: {sender_pubkey}")
        print(f"Получатель: {recipient_address}")
        print(f"Mint: {mint_address}")
        print(f"Сумма: {amount / (10 ** decimals)} токенов")
        
        # 2. Получаем Associated Token Accounts
        print("\n📍 Получение Associated Token Accounts...")
        
        sender_ata = get_associated_token_address(sender_pubkey, mint_pubkey)
        recipient_ata = get_associated_token_address(recipient_pubkey, mint_pubkey)
        
        print(f"ATA отправителя: {sender_ata}")
        print(f"ATA получателя: {recipient_ata}")
        
        # 3. Проверяем баланс отправителя
        print("\n💰 Проверка баланса...")
        
        try:
            sender_balance = await client.get_token_account_balance(sender_ata)
            current_balance = int(sender_balance.value.amount)
            print(f"Баланс отправителя: {current_balance / (10 ** decimals)} токенов")
            
            if current_balance < amount:
                print(f"❌ Недостаточно токенов! Нужно: {amount / (10 ** decimals)}")
                return False
                
        except Exception as e:
            print(f"❌ Ошибка при проверке баланса отправителя: {e}")
            return False
        
        # 4. Проверяем ATA получателя
        print("\n🔍 Проверка ATA получателя...")
        
        recipient_ata_info = await client.get_account_info(recipient_ata)
        need_create_ata = recipient_ata_info.value is None
        
        if need_create_ata:
            print("⚠️ ATA получателя не существует, будет создан")
        else:
            print("✅ ATA получателя уже существует")
        
        # 5. Создаем транзакцию
        print("\n🔨 Создание транзакции...")
        
        transaction = Transaction()
        
        # Добавляем инструкцию создания ATA если нужно
        if need_create_ata:
            print("   Добавляем инструкцию создания ATA...")
            create_ata_ix = create_associated_token_account(
                payer=sender_pubkey,
                owner=recipient_pubkey,
                mint=mint_pubkey,
                token_program_id=TOKEN_PROGRAM_ID
            )
            transaction.add(create_ata_ix)
        
        # Добавляем инструкцию перевода
        print("   Добавляем инструкцию перевода...")
        transfer_ix = transfer_checked(
            TransferCheckedParams(
                program_id=TOKEN_PROGRAM_ID,
                source=sender_ata,
                mint=mint_pubkey,
                dest=recipient_ata,
                owner=sender_pubkey,
                amount=amount,
                decimals=decimals
            )
        )
        transaction.add(transfer_ix)
        
        # 6. Получаем recent blockhash и подписываем
        print("\n✍️ Подписание транзакции...")
        
        recent_blockhash = await client.get_latest_blockhash()
        transaction.recent_blockhash = recent_blockhash.value.blockhash
        transaction.sign(sender_keypair)
        
        # 7. Симулируем транзакцию
        print("\n🧪 Симуляция транзакции...")
        
        simulation = await client.simulate_transaction(transaction)
        if simulation.value.err:
            print(f"❌ Ошибка симуляции: {simulation.value.err}")
            if simulation.value.logs:
                print("Логи:")
                for log in simulation.value.logs:
                    print(f"   {log}")
            return False
        
        print("✅ Симуляция прошла успешно!")
        
        # 8. Отправляем транзакцию
        print("\n📡 Отправка транзакции...")
        
        signature = await client.send_transaction(
            transaction,
            opts={"skip_preflight": False, "preflight_commitment": Confirmed}
        )
        
        print(f"✅ Транзакция отправлена: {signature.value}")
        
        # 9. Ждем подтверждения
        print("\n⏳ Ожидание подтверждения...")
        
        confirmation = await client.confirm_transaction(signature.value, commitment=Confirmed)
        if confirmation.value[0].err:
            print(f"❌ Транзакция не подтверждена: {confirmation.value[0].err}")
            return False
        else:
            print("🎉 Транзакция подтверждена!")
            print(f"Explorer: https://solscan.io/tx/{signature.value}")
            return True
            
    except Exception as e:
        print(f"❌ Общая ошибка: {e}")
        return False
        
    finally:
        await client.close()

async def main():
    """Пример использования"""
    
    # ⚠️ ЗАМЕНИТЕ НА ВАШИ РЕАЛЬНЫЕ ДАННЫЕ
    RPC_URL = "https://api.mainnet-beta.solana.com"
    PRIVATE_KEY = "YOUR_PRIVATE_KEY_BASE58_HERE"  # Ваш приватный ключ в base58
    MINT_ADDRESS = "6FtbGaqgZzti1TxJksBV4PSya5of9VqA9vJNDxPwbonk"
    RECIPIENT_ADDRESS = "RECIPIENT_WALLET_ADDRESS_HERE"  # Адрес получателя
    AMOUNT = 50 * (10 ** 6)  # 50 токенов (с учетом 6 decimals)
    DECIMALS = 6
    
    if PRIVATE_KEY == "YOUR_PRIVATE_KEY_BASE58_HERE":
        print("❌ Пожалуйста, укажите ваш приватный ключ")
        print("   Замените YOUR_PRIVATE_KEY_BASE58_HERE на реальный ключ")
        return
    
    if RECIPIENT_ADDRESS == "RECIPIENT_WALLET_ADDRESS_HERE":
        print("❌ Пожалуйста, укажите адрес получателя")
        print("   Замените RECIPIENT_WALLET_ADDRESS_HERE на реальный адрес")
        return
    
    print("🚀 ПРАВИЛЬНАЯ ОТПРАВКА SPL ТОКЕНОВ")
    print("=" * 50)
    
    success = await send_tokens_correctly(
        rpc_url=RPC_URL,
        private_key_base58=PRIVATE_KEY,
        mint_address=MINT_ADDRESS,
        recipient_address=RECIPIENT_ADDRESS,
        amount=AMOUNT,
        decimals=DECIMALS
    )
    
    if success:
        print("\n🎉 Токены успешно отправлены!")
    else:
        print("\n❌ Ошибка при отправке токенов")

if __name__ == "__main__":
    print("🔧 ИСПРАВЛЕННЫЙ КОД ДЛЯ ОТПРАВКИ SPL ТОКЕНОВ")
    print("Решает проблему InvalidAccountData")
    print("=" * 60)
    print("📝 Для использования:")
    print("1. Замените YOUR_PRIVATE_KEY_BASE58_HERE на ваш приватный ключ")
    print("2. Замените RECIPIENT_WALLET_ADDRESS_HERE на адрес получателя")
    print("3. Запустите: python3 working_example.py")
    print("=" * 60)
    
    # Раскомментируйте для запуска:
    # asyncio.run(main())