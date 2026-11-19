# Data dictionary

## Source: sales

Owner: Retail point-of-sale systems. Grain: one transaction. Refresh: daily export.

| Field | Type | Definition | Quality rule |
|---|---|---|---|
| `sale_id` | text | Source transaction identifier | Required and unique |
| `sale_date` | date | Date of sale | Parseable and standardized to `YYYY-MM-DD` |
| `product_id` | text | Product business key | Must exist in products |
| `customer_id` | text | Customer business key | Missing becomes `CUST_UNKNOWN`; otherwise must exist |
| `branch_id` | text | Branch business key | Must exist in branches |
| `quantity` | integer | Units sold | Positive whole number |
| `unit_price` | decimal | Price per unit in THB | Positive; missing may use valid product list price |
| `discount` | decimal or percent | Discount applied | Standardized to a rate from 0 to 1 |
| `payment_method` | text | Card, Cash, QR, or Bank Transfer | Standardized label; other values become `Other` |

## Source: products

Owner: Merchandising team. Grain: one product.

| Field | Type | Definition | Quality rule |
|---|---|---|---|
| `product_id` | text | Product business key | Required and unique |
| `product_name` | text | Display name | Required |
| `category` | text | Reporting category | Standardized mapping; unmapped values become `Other` |
| `list_price` | decimal | Standard price in THB | Positive numeric value |

## Source: customers

Owner: Customer operations. Grain: one customer.

| Field | Type | Definition | Quality rule |
|---|---|---|---|
| `customer_id` | text | Customer business key | Required and unique |
| `customer_name` | text | Customer display name | Missing becomes `Unknown` |
| `email` | text | Optional contact address | Lowercase; restricted access |
| `segment` | text | Consumer, Small Business, or Corporate | Standardized mapping |

## Source: branches

Owner: Retail operations. Grain: one branch.

| Field | Type | Definition | Quality rule |
|---|---|---|---|
| `branch_id` | text | Branch business key | Required and unique |
| `branch_name` | text | Standard branch name | Trimmed and title-cased |
| `city` | text | Branch city | Required and title-cased |
| `region` | text | Reporting region | Required and standardized |

## Warehouse fact measures

| Field | Definition |
|---|---|
| `gross_revenue` | `quantity × unit_price` |
| `discount_amount` | `gross_revenue × discount_rate` |
| `net_revenue` | `gross_revenue - discount_amount` |
| `unit_price_khr`, `gross_revenue_khr`, `net_revenue_khr` | Corresponding THB amount multiplied by the sale month's KHR per THB rate, rounded half up to 0.01 KHR per record |
| `discount_amount_khr` | Converted gross revenue less converted net revenue, so each receipt balances |
