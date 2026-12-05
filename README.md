# Stripe Multi-Currency FX Payout Reconciliation Engine (STRIPE)

Automates multi-currency payout reconciliation by matching Stripe balance transactions against bank deposits, computing exact FX conversion spreads, intermediary wire fees, and rounding discrepancies to reconcile books instantly.

- **Live Cloud Console & OAuth Install:** https://www.cronorio.com.br/platform-hub/apps/stripe/stripe-multi-currency-fx-payout-reconciliati
- **REST Execution Endpoint:** `https://www.cronorio.com.br/platform-hub/api/stripe/stripe-multi-currency-fx-payout-reconciliati/execute`
- **Webhook Receiver:** `https://www.cronorio.com.br/platform-hub/webhooks/stripe/stripe-multi-currency-fx-payout-reconciliati`
- **Commercial License (Stripe / PIX):** https://www.cronorio.com.br/venture-studio/apps/stripe-multi-currency-fx-payout-reconciliati/checkout.php?plan=Pro&amount=79

## Run Tests Locally
```bash
pytest test_handler.py -v
```
