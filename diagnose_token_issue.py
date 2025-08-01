#!/usr/bin/env python3
"""
Скрипт для диагностики проблем с отправкой токенов в Solana
"""

import asyncio
import json
from solders.pubkey import Pubkey
from solana.rpc.async_api import AsyncClient
from solana.rpc.types import TokenAccountOpts
from spl.token.constants import TOKEN_PROGRAM_ID

# Константы из вашего сообщения
RPC_URL = "https://api.mainnet-beta.solana.com"
SENDER_ADDRESS = "AXrgD3JsogdmGE38xv79adQ71oF1MgVNLwRPoPNcBh6q"
MINT_ADDRESS = "6FtbGaqgZzti1TxJksBV4PSya5of9VqA9vJNDxPwbonk"
TOKEN_ACCOUNT = "8i53MVfkoXooSrhbGoqAn5aduccx48A5rSP22J1Fowuw"
EXPECTED_DECIMALS = 6

async def diagnose_token_issue():
    """Диагностика проблем с токенами"""
    client = AsyncClient(RPC_URL)
    
    try:
        print("🔍 Диагностика проблем с токенами...")
        print(f"RPC URL: {RPC_URL}")
        print(f"Отправитель: {SENDER_ADDRESS}")
        print(f"Mint токена: {MINT_ADDRESS}")
        print(f"Token Account: {TOKEN_ACCOUNT}")
        print("-" * 50)
        
        # 1. Проверяем mint токена
        print("1. Проверка mint токена...")
        mint_pubkey = Pubkey.from_string(MINT_ADDRESS)
        mint_info = await client.get_account_info(mint_pubkey)
        
        if mint_info.value is None:
            print("❌ ОШИБКА: Mint токена не найден!")
            return
        
        print("✅ Mint токена найден")
        
        # Парсим данные mint
        mint_data = mint_info.value.data
        if len(mint_data) >= 44:  # Минимальный размер для mint account
            decimals = mint_data[44]  # Decimals находятся на позиции 44
            print(f"   Decimals в mint: {decimals}")
            if decimals != EXPECTED_DECIMALS:
                print(f"⚠️  ПРЕДУПРЕЖДЕНИЕ: Decimals не совпадают! Ожидалось {EXPECTED_DECIMALS}, найдено {decimals}")
        
        # 2. Проверяем token account отправителя
        print("\n2. Проверка token account отправителя...")
        token_account_pubkey = Pubkey.from_string(TOKEN_ACCOUNT)
        token_account_info = await client.get_account_info(token_account_pubkey)
        
        if token_account_info.value is None:
            print("❌ ОШИБКА: Token account отправителя не найден!")
            return
        
        print("✅ Token account отправителя найден")
        
        # Проверяем владельца token account
        if token_account_info.value.owner != TOKEN_PROGRAM_ID:
            print(f"❌ ОШИБКА: Token account принадлежит неправильной программе: {token_account_info.value.owner}")
            return
        
        # Парсим данные token account
        token_data = token_account_info.value.data
        if len(token_data) >= 72:  # Размер token account
            # Mint (32 bytes at offset 0)
            account_mint = Pubkey(bytes(token_data[0:32]))
            # Owner (32 bytes at offset 32)  
            account_owner = Pubkey(bytes(token_data[32:64]))
            # Amount (8 bytes at offset 64)
            amount = int.from_bytes(token_data[64:72], byteorder='little')
            
            print(f"   Mint в account: {account_mint}")
            print(f"   Владелец: {account_owner}")
            print(f"   Баланс (raw): {amount}")
            
            if str(account_mint) != MINT_ADDRESS:
                print(f"❌ ОШИБКА: Token account привязан к другому mint!")
                print(f"   Ожидался: {MINT_ADDRESS}")
                print(f"   Найден: {account_mint}")
                return
            
            if str(account_owner) != SENDER_ADDRESS:
                print(f"❌ ОШИБКА: Token account принадлежит другому адресу!")
                print(f"   Ожидался: {SENDER_ADDRESS}")
                print(f"   Найден: {account_owner}")
                return
            
            print("✅ Token account корректно настроен")
        
        # 3. Получаем все token accounts отправителя
        print("\n3. Получение всех token accounts отправителя...")
        sender_pubkey = Pubkey.from_string(SENDER_ADDRESS)
        
        token_accounts = await client.get_token_accounts_by_owner(
            sender_pubkey,
            TokenAccountOpts(mint=mint_pubkey)
        )
        
        print(f"   Найдено token accounts: {len(token_accounts.value)}")
        
        for i, account in enumerate(token_accounts.value):
            print(f"   Account {i+1}: {account.pubkey}")
            if str(account.pubkey) == TOKEN_ACCOUNT:
                print("     ✅ Это ваш указанный account")
            else:
                print("     ⚠️  Другой account")
        
        # 4. Проверяем баланс SOL для оплаты комиссий
        print("\n4. Проверка баланса SOL...")
        sol_balance = await client.get_balance(sender_pubkey)
        sol_balance_sol = sol_balance.value / 1_000_000_000  # Конвертируем lamports в SOL
        print(f"   Баланс SOL: {sol_balance_sol:.6f} SOL")
        
        if sol_balance_sol < 0.01:  # Минимум для транзакций
            print("⚠️  ПРЕДУПРЕЖДЕНИЕ: Низкий баланс SOL для оплаты комиссий")
        
        print("\n" + "="*50)
        print("🎯 РЕКОМЕНДАЦИИ:")
        print("1. Убедитесь, что вы используете правильный token account")
        print("2. Проверьте, что получатель имеет инициализированный token account")
        print("3. Убедитесь, что decimals в коде соответствуют mint (6)")
        print("4. Проверьте достаточность баланса SOL для комиссий")
        
    except Exception as e:
        print(f"❌ Ошибка при диагностике: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        await client.close()

if __name__ == "__main__":
    asyncio.run(diagnose_token_issue())