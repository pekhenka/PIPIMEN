#!/usr/bin/env python3
"""
Скрипт для диагностики проблем с отправкой SPL токенов на Solana
"""

import asyncio
import json
from solana.rpc.async_api import AsyncClient
from solders.pubkey import Pubkey
from spl.token.async_client import AsyncToken
from spl.token.constants import TOKEN_PROGRAM_ID

async def diagnose_token_accounts():
    """Диагностирует проблемы с token accounts"""
    
    # Ваши данные из сообщения об ошибке
    rpc_url = "https://api.mainnet-beta.solana.com"
    sender_address = "AXrgD3JsogdmGE38xv79adQ71oF1MgVNLwRPoPNcBh6q"
    mint_address = "6FtbGaqgZzti1TxJksBV4PSya5of9VqA9vJNDxPwbonk"
    sender_token_account = "8i53MVfkoXooSrhbGoqAn5aduccx48A5rSP22J1Fowuw"
    
    client = AsyncClient(rpc_url)
    
    try:
        print("🔍 Диагностика SPL Token проблемы...")
        print("=" * 50)
        
        # 1. Проверяем mint токена
        print(f"1. Проверяем mint токена: {mint_address}")
        try:
            mint_pubkey = Pubkey.from_string(mint_address)
            mint_info = await client.get_account_info(mint_pubkey)
            
            if mint_info.value is None:
                print("❌ ОШИБКА: Mint токена не найден!")
                return
            else:
                print("✅ Mint токена найден")
                
                # Получаем информацию о mint
                token = AsyncToken(client, mint_pubkey, TOKEN_PROGRAM_ID, None)
                mint_data = await token.get_mint_info()
                print(f"   Decimals: {mint_data.decimals}")
                print(f"   Supply: {mint_data.supply}")
                
        except Exception as e:
            print(f"❌ ОШИБКА при проверке mint: {e}")
            return
        
        # 2. Проверяем отправителя
        print(f"\n2. Проверяем отправителя: {sender_address}")
        try:
            sender_pubkey = Pubkey.from_string(sender_address)
            sender_info = await client.get_account_info(sender_pubkey)
            
            if sender_info.value is None:
                print("❌ ОШИБКА: Аккаунт отправителя не найден!")
                return
            else:
                print("✅ Аккаунт отправителя найден")
                balance = await client.get_balance(sender_pubkey)
                print(f"   SOL баланс: {balance.value / 1e9:.9f} SOL")
                
        except Exception as e:
            print(f"❌ ОШИБКА при проверке отправителя: {e}")
            return
        
        # 3. Проверяем token account отправителя
        print(f"\n3. Проверяем token account отправителя: {sender_token_account}")
        try:
            sender_token_pubkey = Pubkey.from_string(sender_token_account)
            sender_token_info = await client.get_account_info(sender_token_pubkey)
            
            if sender_token_info.value is None:
                print("❌ ОШИБКА: Token account отправителя не найден!")
                return
            else:
                print("✅ Token account отправителя найден")
                
                # Получаем баланс токенов
                token_balance = await client.get_token_account_balance(sender_token_pubkey)
                print(f"   Token баланс: {token_balance.value.ui_amount}")
                print(f"   Decimals: {token_balance.value.decimals}")
                
                # Проверяем владельца token account
                token_account_data = await client.get_account_info(sender_token_pubkey)
                if token_account_data.value:
                    print(f"   Размер данных: {len(token_account_data.value.data)} байт")
                    print(f"   Владелец программы: {token_account_data.value.owner}")
                    
                    # Проверяем, что это правильная программа токенов
                    if str(token_account_data.value.owner) != str(TOKEN_PROGRAM_ID):
                        print(f"❌ ОШИБКА: Token account принадлежит неправильной программе!")
                        print(f"   Ожидается: {TOKEN_PROGRAM_ID}")
                        print(f"   Получено: {token_account_data.value.owner}")
                        return
                    else:
                        print("✅ Token account принадлежит правильной программе")
                
        except Exception as e:
            print(f"❌ ОШИБКА при проверке token account отправителя: {e}")
            return
            
        # 4. Анализируем возможные причины ошибки
        print(f"\n4. 🔍 Анализ возможных причин ошибки 'InvalidAccountData':")
        print("=" * 50)
        
        print("Возможные причины:")
        print("1. ❌ Token account получателя не существует или не инициализирован")
        print("2. ❌ Неправильно указан mint адрес в транзакции")
        print("3. ❌ Неправильно указаны decimals")
        print("4. ❌ Token account поврежден или имеет неправильную структуру данных")
        print("5. ❌ Используется неправильный Associated Token Account адрес")
        
        print(f"\n5. 💡 Рекомендации для исправления:")
        print("=" * 50)
        print("1. Убедитесь, что создаете Associated Token Account для получателя ПЕРЕД отправкой")
        print("2. Проверьте правильность mint адреса в коде")
        print("3. Убедитесь, что используете правильное количество decimals (6)")
        print("4. Используйте get_associated_token_address() для получения правильного адреса")
        print("5. Добавьте инструкцию create_associated_token_account_idempotent()")
        
    except Exception as e:
        print(f"❌ Общая ошибка: {e}")
    
    finally:
        await client.close()

if __name__ == "__main__":
    asyncio.run(diagnose_token_accounts())