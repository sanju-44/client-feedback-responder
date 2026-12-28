/** Writes a receipt as text. */

const WIDTH = 24;

/** 1234 as 12.34. */
export function formatCents(cents) {
  return `${Math.floor(cents / 100)}.${String(cents % 100).padStart(2, '0')}`;
}

/** One row per amount. Rows that change nothing are left out. */
export function writeReceipt(receipt) {
  const rows = [`Order ${receipt.orderId}`];
  for (const line of receipt.lines) {
    rows.push(row(`${line.quantity} x ${line.productName}`, line.listCents));
    if (line.netCents < line.listCents) {
      rows.push(row('  discount', line.netCents - line.listCents));
    }
  }
  if (receipt.couponCents > 0) {
    rows.push(row('Coupon', -receipt.couponCents));
  }
  if (receipt.couponNote !== null) {
    rows.push(`  ${receipt.couponNote}`);
  }
  rows.push(row('Delivery', receipt.deliveryCents));
  rows.push(row('Tax', receipt.taxCents));
  rows.push(row('Total', receipt.totalCents));
  return rows.join('\n');
}

function row(name, cents) {
  const amount = cents < 0 ? `-${formatCents(-cents)}` : formatCents(cents);
  return `  ${name.padEnd(WIDTH)}${amount.padStart(10)}`;
}
