#!/usr/bin/env python3
"""
Простой тестовый скрипт для отправки SPL токенов
Демонстрирует правильное решение проблемы InvalidAccountData
"""

import asyncio
from solana.rpc.async_api import AsyncClient
from solders.pubkey import Pubkey
from spl.token.instructions import get_associated_token_address

async def check_recipient_ata():
    """Проверяет Associated Token Account получателя"""
    
    # Ваши данные
    rpc_url = "https://api.mainnet-beta.solana.com"
    mint_address = "6FtbGaqgZzti1TxJksBV4PSya5of9VqA9vJNDxPwbonk"
    
    # Пример адреса получателя (замените на реальный)
    recipient_address = "11111111111111111111111111111112"  # Системный аккаунт как пример
    
    client = AsyncClient(rpc_url)
    
    try:
        print("🔍 Проверяем Associated Token Account получателя...")
        print("=" * 60)
        
        mint_pubkey = Pubkey.from_string(mint_address)
        recipient_pubkey = Pubkey.from_string(recipient_address)
        
        # Вычисляем правильный Associated Token Account адрес
        recipient_ata = get_associated_token_address(recipient_pubkey, mint_pubkey)
        
        print(f"Получатель: {recipient_address}")
        print(f"Mint токена: {mint_address}")
        print(f"Associated Token Account: {recipient_ata}")
        
        # Проверяем, существует ли ATA
        ata_info = await client.get_account_info(recipient_ata)
        
        if ata_info.value is None:
            print("❌ Associated Token Account НЕ СУЩЕСТВУЕТ!")
            print("   Это и есть причина ошибки InvalidAccountData")
            print("   Решение: создать ATA перед отправкой токенов")
            
            print(f"\n💡 Для создания ATA выполните:")
            print(f"   1. Добавьте инструкцию create_associated_token_account")
            print(f"   2. Или используйте create_associated_token_account_idempotent")
            print(f"   3. Стоимость создания ATA: ~0.00204 SOL")
            
        else:
            print("✅ Associated Token Account СУЩЕСТВУЕТ!")
            print("   Можно отправлять токены напрямую")
            
            # Проверяем баланс токенов получателя
            try:
                balance = await client.get_token_account_balance(recipient_ata)
                print(f"   Текущий баланс получателя: {balance.value.ui_amount} токенов")
            except Exception as e:
                print(f"   Ошибка при получении баланса: {e}")
        
        print(f"\n🔧 Исправленный код должен:")
        print("=" * 60)
        print("1. ✅ Проверить существование ATA получателя")
        print("2. ✅ Создать ATA если его нет")
        print("3. ✅ Использовать правильный адрес ATA") 
        print("4. ✅ Использовать transfer_checked с правильными decimals")
        print("5. ✅ Симулировать транзакцию перед отправкой")
        
    except Exception as e:
        print(f"❌ Ошибка: {e}")
    
    finally:
        await client.close()

if __name__ == "__main__":
    print("🧪 Тестовая проверка Associated Token Account")
    print("=" * 60)
    asyncio.run(check_recipient_ata())