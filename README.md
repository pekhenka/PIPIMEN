# Исправление ошибки InvalidAccountData при отправке SPL токенов

## 🔍 Проблема

Вы получили ошибку:
```
SendTransactionPreflightFailureMessage { 
  message: "Transaction simulation failed: Error processing Instruction 0: invalid account data for instruction"
}
```

## 🎯 Причина

Основная причина ошибки `InvalidAccountData` при использовании инструкции `TransferChecked` - это **отсутствие Associated Token Account (ATA) у получателя**.

## ✅ Решение

### 1. Установите зависимости

```bash
pip install -r requirements.txt
```

### 2. Запустите диагностику

```bash
python diagnose_token_issue.py
```

Этот скрипт проверит:
- ✅ Существование mint токена
- ✅ Аккаунт отправителя и его баланс
- ✅ Token account отправителя
- ✅ Правильность данных аккаунтов

### 3. Используйте исправленный код

Откройте `fixed_token_sender.py` и:

1. **Замените переменные на ваши реальные данные:**
   ```python
   PRIVATE_KEY = "ваш_приватный_ключ"  # base58 или JSON формат
   RECIPIENTS = ["адрес_получателя_1", "адрес_получателя_2"]
   ```

2. **Запустите исправленный скрипт:**
   ```bash
   python fixed_token_sender.py
   ```

## 🔧 Ключевые исправления

### 1. Автоматическое создание Associated Token Account

```python
# Проверяем, существует ли ATA получателя
recipient_ata_info = await self.client.get_account_info(recipient_ata)

if recipient_ata_info.value is None:
    # Создаем ATA если его нет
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
```

### 2. Правильное использование get_associated_token_address

```python
# Получаем правильный адрес ATA
recipient_ata = get_associated_token_address(recipient_pubkey, mint_pubkey)
```

### 3. Симуляция перед отправкой

```python
# Симулируем транзакцию перед отправкой
simulation = await self.client.simulate_transaction(transaction)
if simulation.value.err:
    print(f"Ошибка симуляции: {simulation.value.err}")
    continue
```

## 📋 Чек-лист исправлений

- ✅ Создание Associated Token Account для каждого получателя
- ✅ Использование правильных адресов ATA
- ✅ Проверка существования аккаунтов перед отправкой
- ✅ Симуляция транзакций
- ✅ Правильная обработка ошибок
- ✅ Поддержка разных форматов приватных ключей

## 🚨 Важные замечания

1. **Associated Token Account стоит SOL** - создание ATA требует ~0.00204 SOL
2. **Проверяйте баланс SOL** - убедитесь, что у вас достаточно SOL для создания ATA
3. **Тестируйте на devnet** - сначала протестируйте на devnet перед mainnet
4. **Правильные decimals** - убедитесь, что используете правильное количество decimals (6 для вашего токена)

## 🔗 Полезные ссылки

- [Solana Token Program](https://spl.solana.com/token)
- [Associated Token Account Program](https://spl.solana.com/associated-token-account)
- [Solana Python Documentation](https://solana-py.readthedocs.io/)

## 💡 Дополнительные советы

- Используйте `create_associated_token_account_idempotent` для безопасного создания ATA
- Всегда проверяйте симуляцию транзакции перед отправкой
- Мониторьте логи транзакций для отладки
- Используйте правильные commitment levels для подтверждений