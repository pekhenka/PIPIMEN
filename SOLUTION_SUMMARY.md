# 🔧 Решение проблемы InvalidAccountData

## ❌ Проблема
Ошибка `InvalidAccountData` при отправке токенов Solana в инструкции `TransferChecked`.

## 🎯 Причина
**Получатель не имеет инициализированного Associated Token Account (ATA)** для данного токена.

## ✅ Решение
Автоматически создавать ATA для получателя перед отправкой токенов.

## 🚀 Как использовать

### 1. Установка
```bash
python3 -m venv venv
source venv/bin/activate
pip install solana solders spl-token
```

### 2. Диагностика (опционально)
```bash
python diagnose_token_issue.py
```

### 3. Отправка токенов
```bash
python simple_token_sender.py
```

## 📋 Ваши данные (проверены ✅)
- **Mint**: `6FtbGaqgZzti1TxJksBV4PSya5of9VqA9vJNDxPwbonk`
- **Decimals**: `6` ✅
- **Token Account**: `8i53MVfkoXooSrhbGoqAn5aduccx48A5rSP22J1Fowuw` ✅
- **Баланс**: `100 токенов` ✅
- **SOL баланс**: `0.37 SOL` ✅

## 🔑 Ключевые изменения в коде

```python
# 1. Проверяем существование ATA получателя
recipient_ata = get_associated_token_address(recipient_pubkey, mint_pubkey)
needs_creation = (await client.get_account_info(recipient_ata)).value is None

# 2. Создаем ATA если нужно
if needs_creation:
    create_ata_ix = create_associated_token_account(
        payer=sender_pubkey,
        owner=recipient_pubkey, 
        mint=mint_pubkey
    )
    instructions.append(create_ata_ix)

# 3. Добавляем transfer инструкцию
transfer_ix = transfer_checked(...)
instructions.append(transfer_ix)
```

## 🎉 Результат
Токены отправляются успешно без ошибки `InvalidAccountData`!