# Connect WhatsApp

How to try the bot with real one-to-one WhatsApp messages on a laptop. The real group comes later: it needs an Official Business Account.

Meta moves its menus now and then, so names on the screen may differ a little.

## 1. In Meta's developer portal

1. Create an app at https://developers.facebook.com and add WhatsApp to it. Meta creates a test number for you.
2. On the WhatsApp page for API setup, add your own phone as a recipient and confirm the code. A test number can only write to people on that list.
3. Send yourself the sample message from the same page. If it arrives, Meta's side works.
4. Note three things. **Never paste the two secrets into a chat, a ticket or a file in git.**

| What | Where | Secret |
| --- | --- | --- |
| Phone number ID (not the phone number itself) | API setup page | No |
| Access token | API setup page | Yes |
| App secret | App settings, Basic | Yes |

The token from the API setup page stops working after a few hours. For longer trials, create a system user in Meta's business settings and generate a token there with the permissions `whatsapp_business_messaging` and `whatsapp_business_management`.

## 2. On the laptop

1. Open `.env` and add:

   ```
   SUPPORT_WHATSAPP_ACCESS_TOKEN=<the access token>
   SUPPORT_WHATSAPP_APP_SECRET=<the app secret>
   SUPPORT_WHATSAPP_VERIFY_TOKEN=<a long text you make up>
   ```

2. Create a folder called `data` in the project, and copy `deploy/local/whatsapp-group.example.json` into it as `whatsapp-group.json`. Git ignores `data/`, and Claude may not read it. Fill in the phone number ID as `channel_group_id`, and the people the bot replies to, with their phone numbers and country codes.
3. Run:

   ```bash
   make whatsapp        # starts everything, the webhook included
   make whatsapp-group  # loads the people from data/whatsapp-group.json
   ```

If the webhook does not start, `docker logs group-support-bot-whatsapp-1` names the setting that is missing.

## 3. Let Meta reach the laptop

**Ask your company first whether this is allowed.** The tunnel gives the webhook a public address. Nothing else on the laptop can be reached through it, and messages that Meta did not sign are refused. The messages do pass through Cloudflare, so use the tunnel for trials only.

1. Run `make tunnel`. It prints the callback URL.
2. In Meta's portal, open the WhatsApp configuration page. Enter that URL and your verify token, then save.
3. Subscribe to the webhook field `messages`.

`make tunnel-address` shows the address again. Run `make tunnel-down` when you finish. The address is new each time the tunnel starts, so repeat step 2 then.

## 4. Try it

Write to the test number from a phone that is on the list, for example "The login page shows an error". The reply should arrive within about 20 seconds. You can follow along at http://localhost:8000/simulator?group=grp_whatsapp.

## When it does not work

| You see | Likely reason |
| --- | --- |
| `make tunnel` says it is not connected | The network, or a company rule on the laptop, blocks outgoing port 7844. Try another network. If it is a company rule, ask IT; do not work around it |
| Meta refuses the callback URL | The tunnel or the webhook is not running, or the verify token differs |
| Your message does not show up on the page | The field `messages` is not subscribed, the phone number ID is wrong, or Meta's app is in development mode: Meta does not send every notification then |
| It is sorted, but there is no reply | It was not an issue, or your number is not on the list with `gets_reply` |
| The reply says "may not have arrived" | Look for `whatsapp_error_code` in `docker logs group-support-bot-worker-1` |

| Error code | Meaning |
| --- | --- |
| 190 or 0 | The access token has expired or is wrong. Put a new one in `.env` and run `make whatsapp` |
| 131030 | The phone is not on the test number's list of recipients |
| 131047 | More than 24 hours since the person last wrote |
| 131042 | Something is wrong with the payment method |

## Costs

Receiving is free. The first 1,000 normal replies a month are free for each phone number, and Meta stops delivering after that unless a payment method is set. In a group, a reply counts once for each person who receives it. Source: https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing (read on 2026-12-28).
