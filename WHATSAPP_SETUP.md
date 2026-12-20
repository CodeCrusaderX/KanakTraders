# WhatsApp Automatic Document Sending — Setup

When a Sale bill, Purchase bill, Receipt or Payment is saved, its PDF is
automatically sent to the party's mobile number on WhatsApp. A party's
account statement can be sent on demand. Every attempt is recorded in the
`whatsapp_outbox` table (`GET /api/whatsapp/outbox`), failures can be
retried (`POST /api/whatsapp/outbox/<id>/retry`), and Meta delivery/read
statuses update the outbox through the webhook.

Business-initiated WhatsApp messages must use pre-approved **template**
messages, so the code sends each PDF as the document header of a utility
template. Utility templates to Indian numbers cost about ₹0.115 per
delivered message at Meta's list rate (plus GST).

## 1. Meta account setup (one time, shop owner)

1. Create a Meta Business account and a WhatsApp Business Account at
   business.facebook.com.
2. Register a dedicated shop mobile number for the WhatsApp Business
   Platform. Note: a number registered on the API cannot simultaneously be
   used in the WhatsApp / WhatsApp Business mobile app.
3. Add a payment method (INR billing) in Meta Billing Hub.
4. In developers.facebook.com, create an app, add the **WhatsApp**
   product, and note the **Phone Number ID**.
5. Create a **System User** in Business Settings, give it access to the
   WhatsApp account/app, and generate a **permanent access token** with
   `whatsapp_business_messaging` and `whatsapp_business_management`
   permissions. (The temporary token in the dashboard expires in 24 hours —
   do not use it in production.)

## 2. Create the templates (WhatsApp Manager → Message Templates)

Create each template as category **Utility**, language **English (en)**,
with a **Document** header. The body must contain exactly three variables:
`{{1}}` party name, `{{2}}` document number, `{{3}}` amount.

| Template name (default) | Body text |
|---|---|
| `sale_bill` | `Namaste {{1}}, your bill no. {{2}} of Rs. {{3}} is attached. Thank you for your purchase.` |
| `purchase_bill` | `Namaste {{1}}, purchase bill no. {{2}} of Rs. {{3}} is attached for your records.` |
| `payment_receipt` | `Namaste {{1}}, we have received your payment of Rs. {{3}}. Receipt no. {{2}} is attached.` |
| `payment_made` | `Namaste {{1}}, we have made a payment of Rs. {{3}} to you. Payment voucher no. {{2}} is attached.` |
| `party_statement` | `Namaste {{1}}, your account statement is attached. Your current balance is Rs. {{3}}.` |

Keep the text purely transactional (no offers/discounts), otherwise Meta
reclassifies it as Marketing at a much higher per-message price. Approval
usually takes from a few minutes to 24 hours. Template names can be
overridden with the `WHATSAPP_TEMPLATE_*` environment variables below.

## 3. Environment variables (PythonAnywhere → Web → Environment variables)

```
WHATSAPP_TOKEN=<permanent system user token>
WHATSAPP_PHONE_ID=<phone number ID>
WHATSAPP_COUNTRY_CODE=91
WHATSAPP_TEMPLATE_LANGUAGE=en
WHATSAPP_VERIFY_TOKEN=<any secret string you choose>
# Optional:
WHATSAPP_AUTO_SEND=1            # set 0 to disable automatic sending
WHATSAPP_TEMPLATE_SALE_BILL=sale_bill
WHATSAPP_TEMPLATE_PURCHASE_BILL=purchase_bill
WHATSAPP_TEMPLATE_RECEIPT=payment_receipt
WHATSAPP_TEMPLATE_PAYMENT=payment_made
WHATSAPP_TEMPLATE_PARTY_STATEMENT=party_statement
```

Free PythonAnywhere accounts can only call allowlisted sites;
`graph.facebook.com` is covered by the `.facebook.com` allowlist entry,
but a paid account removes outbound restrictions entirely.

## 4. Webhook for delivery status (optional but recommended)

In the Meta app dashboard → WhatsApp → Configuration, set:

- Callback URL: `https://codecrusaderx.pythonanywhere.com/api/whatsapp/webhook`
- Verify token: the same value as `WHATSAPP_VERIFY_TOKEN`
- Subscribe to the `messages` field.

Outbox rows then move `sent → delivered → read` (or `failed` with Meta's
error) automatically.

## 5. Behaviour and controls

- Sending happens in a background thread after save; billing never waits
  for Meta and never fails because of WhatsApp.
- If the party has no mobile number, has `whatsapp_opt_in = false`, or
  WhatsApp is not configured, the outbox row is marked `skipped` with the
  reason. Nothing is sent.
- Manual (re)send endpoints: `POST /api/sales/<id>/send-whatsapp`,
  `/api/purchases/<id>/send-whatsapp`, `/api/receipts/<id>/send-whatsapp`,
  `/api/payments/<id>/send-whatsapp`,
  `POST /api/whatsapp/party-statement/<party_id>/send`.
- Editing or deleting a document does **not** auto-send; use the manual
  resend for a revised bill.
- Take the customer's consent for WhatsApp messages (e.g. at first
  billing) and set `whatsapp_opt_in` to false for anyone who opts out.
