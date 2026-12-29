# Sample code: order pricing

One small service, written three times: it works out what a customer pays for an order. It has no pages, no web API and no database. All products, coupons and tax rates are made up. The bot reads the Java version as the demo client's code, to tell our team whether it explains an issue. It never runs it. It lists each file with the first line of its first `/** */` comment, so keep that line telling what the file is for.

| Folder | Language | Run it from that folder |
| --- | --- | --- |
| `python/` | Python 3.10 or newer | `python main.py ../orders.txt` |
| `nodejs/` | Node.js 20 or newer | `node main.js ../orders.txt` |
| `java/` | Java 17 or newer | `java Main.java ../orders.txt` with Java 22 or newer; before that, `javac -d build Main.java` and then `java -cp build Main ../orders.txt` |

Each program prices the orders in `orders.txt`, prints the receipts and compares every total with the expected one. The last line has to be `0 wrong`.

## The steps, in `service`

| Folder in `pricing/` | What it does |
| --- | --- |
| `validation` | Refuses an order without products, with an unknown product or country, or with a quantity outside 1 to 999 |
| `catalog` | Product names, prices, weights |
| `discounts` | 5 % from 10 pieces and 10 % from 50, or the customer's own discount: the larger one counts. Then a coupon, if the order may use it |
| `delivery` | The fee by weight and distance; free from a certain value; more than 20 kg is not sent |
| `tax` | Two rates per country. No tax outside the four tax countries |
| `money` | Percentages, and splitting an amount without losing a cent |
| `model`, `files` | The order and the receipt; reading and writing them as text |

A change of a rule goes into all three languages and into `orders.txt`.
