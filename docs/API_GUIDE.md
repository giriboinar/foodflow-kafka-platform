# API guide

Base URL: `http://localhost:8000`. Interactive docs: `/docs` (OpenAPI).
Auth: `Authorization: Bearer <token>` from login/register responses.
All money values are integer rupees. Errors use FastAPI's
`{"detail": "..."}` shape; illegal order transitions return **409**.

## Auth & profile

| Method | Path | Body | Notes |
| --- | --- | --- | --- |
| POST | `/api/auth/register` | `{name, email, password, role?, phone?}` | role: customer/owner/partner/admin |
| POST | `/api/auth/login` | `{email, password}` | returns `{user, token}` |
| POST | `/api/auth/logout` | — | deletes the session |
| GET | `/api/auth/me` | — | current user |
| GET/POST | `/api/addresses` | address fields | current user's addresses |
| GET | `/api/notifications` | — | current user's notices |

## Discovery

| Method | Path | Query |
| --- | --- | --- |
| GET | `/api/restaurants` | `search`, `cuisine`, `veg` (true/false), `sort` (rating/delivery_time/cost) |
| GET | `/api/restaurants/{id}` | — |
| GET | `/api/restaurants/{id}/menu` | — |
| GET | `/api/menu/search` | `q` |

## Orders (customer)

| Method | Path | Body | Notes |
| --- | --- | --- | --- |
| POST | `/api/orders` | `{restaurant_id, items:[{menu_item_id, qty, options}], address_id?, coupon?, payment_method?, payment_simulate?}` | `Idempotency-Key` header returns the existing order on retry. `payment_simulate: "fail"` forces the payment-failed path. |
| GET | `/api/orders` | — | own orders, newest first |
| GET | `/api/orders/{id}` | — | own order (or any, for staff roles) |
| POST | `/api/orders/{id}/cancel` | — | only from PLACED / PAYMENT_CONFIRMED |
| GET | `/api/orders/{id}/tracking` | — | order + trail + delivery + simulated route |

## Restaurant portal (owner/admin)

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/api/restaurant/orders` | own restaurants' orders |
| POST | `/api/restaurant/orders/{id}/accept` | PAYMENT_CONFIRMED → ACCEPTED |
| POST | `/api/restaurant/orders/{id}/reject` | → REJECTED |
| POST | `/api/restaurant/orders/{id}/status` | `{status: PREPARING\|READY}` |
| GET/PUT | `/api/restaurant/menu`, `/api/restaurant/menu/{id}` | availability + price |
| GET | `/api/restaurant/stats` | totals, delivered, revenue, pending |

## Delivery portal (partner/admin)

| Method | Path | Notes |
| --- | --- | --- |
| POST | `/api/delivery/availability` | `{available: bool}`; becoming available assigns pending deliveries |
| GET | `/api/delivery/assigned` | own deliveries |
| POST | `/api/delivery/orders/{id}/accept` | take the assignment |
| POST | `/api/delivery/orders/{id}/pickup` | → PICKED_UP |
| POST | `/api/delivery/orders/{id}/deliver` | → DELIVERED |
| POST | `/api/delivery/location` | `{order_id, lat, lng}` simulated point |
| GET | `/api/delivery/history`, `/api/delivery/earnings` | delivered list, Rs 40 per delivery (simulated) |

## Admin (admin only)

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/api/admin/overview` | customers, restaurants, partners, orders, revenue |
| GET | `/api/admin/orders` | all orders |
| GET | `/api/admin/events` | outbox published/pending per topic, DLQ total, stats |

## Metrics

`GET /api/metrics` — Prometheus text format:
`foodflow_orders_total`, `foodflow_events_published_total`,
`foodflow_events_pending_total`, `foodflow_dlq_total`.

## Telugu lo ardam

**API ante enti?** Frontend (website) backend tho matlade dooram. Prati pani ki oka URL untundi — login ki `/api/auth/login`, order ki `/api/orders`. Token ante temporary pass — login ayyaka vastundi, prati request lo chupinchali.
