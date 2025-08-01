# Решение ошибки InvalidAccountData при отправке токенов Solana

## Проблема

Вы получили ошибку:
```
SendTransactionPreflightFailureMessage { 
  message: "Transaction simulation failed: Error processing Instruction 0: invalid account data for instruction", 
  data: RpcSimulateTransactionResult { 
    err: Some(InstructionError(0, InvalidAccountData)), 
    logs: Some([
      "Program TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA invoke [1]", 
      "Program log: Instruction: TransferChecked", 
      "Program log: Error: InvalidAccountData", 
      "Program TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA consumed 2984 of 200000 compute units", 
      "Program TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA failed: invalid account data for instruction"
    ])
  }
}
```

## Причина ошибки

Ошибка `InvalidAccountData` в инструкции `TransferChecked` обычно возникает по следующим причинам:

1. **❌ Основная причина**: Получатель не имеет инициализированного Associated Token Account (ATA) для данного токена
2. **❌ Неправильный mint адрес**: Указан неверный адрес mint токена
3. **❌ Неправильные decimals**: Количество десятичных знаков не соответствует mint
4. **❌ Неправильный token account**: Используется неверный token account отправителя

## Диагностика

Запустите диагностический скрипт для проверки всех параметров:

```bash
source venv/bin/activate
python diagnose_token_issue.py
```

Этот скрипт проверит:
- ✅ Существование mint токена
- ✅ Правильность decimals
- ✅ Существование и корректность token account отправителя
- ✅ Баланс SOL для оплаты комиссий
- ✅ Все token accounts отправителя

## Решение

### Вариант 1: Упрощенный скрипт (рекомендуется)

Используйте `simple_token_sender.py` - он автоматически создает Associated Token Account для получателя если его нет:

```bash
source venv/bin/activate
python simple_token_sender.py
```

### Вариант 2: Полнофункциональный скрипт

Используйте `fixed_token_sender.py` для отправки токенов нескольким получателям:

```bash
source venv/bin/activate
python fixed_token_sender.py
```

## Ключевые изменения в коде

### 1. Проверка существования token account получателя

```python
# Проверяем, существует ли token account получателя
recipient_ata = get_associated_token_address(recipient_pubkey, mint_pubkey)
recipient_account_info = await client.get_account_info(recipient_ata)
needs_creation = recipient_account_info.value is None
```

### 2. Создание ATA если необходимо

```python
if needs_creation:
    create_ata_ix = create_associated_token_account(
        payer=sender_pubkey,
        owner=recipient_pubkey,
        mint=mint_pubkey,
        token_program_id=TOKEN_PROGRAM_ID,
        associated_token_program_id=ASSOCIATED_TOKEN_PROGRAM_ID
    )
    instructions.append(create_ata_ix)
```

### 3. Правильное создание транзакции

```python
# Создаем сообщение
message = MessageV0.try_compile(
    payer=sender_pubkey,
    instructions=instructions,
    address_lookup_table_accounts=[],
    recent_blockhash=recent_blockhash.value.blockhash,
)

# Создаем и подписываем транзакцию
transaction = Transaction.new_unsigned(message)
transaction.sign([keypair], recent_blockhash.value.blockhash)
```

## Установка зависимостей

```bash
# Создание виртуального окружения
python3 -m venv venv
source venv/bin/activate

# Установка зависимостей
pip install solana solders spl-token
```

## Ваши данные

- **RPC URL**: `https://api.mainnet-beta.solana.com`
- **Отправитель**: `AXrgD3JsogdmGE38xv79adQ71oF1MgVNLwRPoPNcBh6q`
- **Mint токена**: `6FtbGaqgZzti1TxJksBV4PSya5of9VqA9vJNDxPwbonk`
- **Token Account**: `8i53MVfkoXooSrhbGoqAn5aduccx48A5rSP22J1Fowuw`
- **Decimals**: `6`
- **Баланс**: `100 токенов`

Все ваши данные корректны! Проблема была только в отсутствии token account у получателя.

## Файлы в проекте

- `diagnose_token_issue.py` - Диагностика проблем с токенами
- `simple_token_sender.py` - Упрощенный отправитель (рекомендуется)
- `fixed_token_sender.py` - Полнофункциональный отправитель
- `test_imports.py` - Проверка импортов библиотек
- `requirements.txt` - Зависимости проекта

## Примечания

1. **Безопасность**: Никогда не публикуйте свой приватный ключ
2. **Тестирование**: Сначала протестируйте на devnet с небольшими суммами
3. **Комиссии**: Убедитесь, что у вас достаточно SOL для оплаты комиссий
4. **Подтверждения**: Дождитесь подтверждения транзакции перед повторной отправкой