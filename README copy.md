# 🛒 FreshBasket — Full-Stack Grocery App

## Tech Stack
- **Backend**: Python + Flask + SQLite
- **Frontend**: HTML/CSS/JavaScript (single file)
- **Database**: SQLite (auto-created on first run)

## Quick Start

### 1. Install dependencies
```bash
pip install flask
```

### 2. Run the backend
```bash
cd freshbasket
python app.py
```

### 3. Open the website
Go to → **http://localhost:5000**

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/categories` | List all categories with product counts |
| GET | `/api/products` | List products (filter by `?q=`, `?category=`, `?sort=`) |
| GET | `/api/products/<id>` | Get single product |
| GET | `/api/cart/<session_id>` | View cart |
| POST | `/api/cart/<session_id>/add` | Add item `{product_id, qty}` |
| POST | `/api/cart/<session_id>/update` | Update qty `{product_id, qty}` |
| DELETE | `/api/cart/<session_id>/clear` | Clear cart |
| GET | `/api/wishlist/<session_id>` | View wishlist |
| POST | `/api/wishlist/<session_id>/toggle` | Toggle wishlist item `{product_id}` |
| POST | `/api/orders` | Place order `{name, phone, address, items, session_id}` |
| GET | `/api/orders/<id>` | Track order |
| PUT | `/api/orders/<id>/status` | Update order status `{status}` |
| POST | `/api/auth/register` | Register `{name, email, password}` |
| POST | `/api/auth/login` | Login `{email, password}` |
| GET | `/api/admin/stats` | Dashboard stats |
| POST | `/api/admin/products` | Add product |
| PUT | `/api/admin/products/<id>` | Update product |

## Project Structure
```
freshbasket/
├── app.py              ← Flask backend (all routes + DB)
├── requirements.txt
├── instance/
│   └── freshbasket.db  ← SQLite database (auto-created)
└── static/
    └── index.html      ← Frontend (talks to API)
```

## Features
- ✅ SQLite database with products, categories, orders, cart, users
- ✅ Session-based cart (no login needed)
- ✅ Wishlist per session
- ✅ Order placement with server-side price validation & stock deduction
- ✅ User registration & login (SHA-256 hashed passwords)
- ✅ Admin stats endpoint
- ✅ CORS enabled (works with any frontend)
- ✅ Product search, filter by category, sort by price/rating
