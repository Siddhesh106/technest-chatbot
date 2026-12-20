# TechNest Storefront & Chat Widget — Interactive Testing Report

Tested in real headless Microsoft Edge via Playwright (`tests/e2e/test_store_and_chat.py`) at **`1280×800`** (desktop) and **`390×844`** (mobile) with **`0` console errors and `0` console warnings**.

## Interactive Elements Checklist

| Element | Expected Result | Actual Result | Pass/Fail |
|---|---|---|---|
| **Brand Logo (`TechNest`)** | Resets category/search filters, clears hash, returns to home view | Restored all 9 product cards and cleared active category | **PASS** |
| **Nav: `Laptops`** | Filters grid to `laptops`, marks active, updates URL to `#laptops` | URL updated to `#laptops`; 3 laptop cards rendered | **PASS** |
| **Nav: `Audio`** | Filters grid to `audio`, marks active, updates URL to `#audio` | URL updated to `#audio`; 3 audio cards rendered | **PASS** |
| **Nav: `Wearables`** | Filters grid to `wearables`, marks active, updates URL to `#wearables` | URL updated to `#wearables`; 3 wearable cards rendered | **PASS** |
| **Nav: `Deals`** | Filters grid to `"deal": true` items, updates URL to `#deals` | URL updated to `#deals`; 4 deal cards rendered | **PASS** |
| **Browser Back/Forward (`hashchange`)** | Restores category view matching URL hash | `page.go_back()` from `#deals` returned to `#laptops` (3 cards) | **PASS** |
| **Search Icon Button** | Opens/closes search bar and focuses `#search-input` | Toggled search bar open and focused input | **PASS** |
| **Search Input (200ms debounce)** | Filters by name/category; shows `"No products found"` when empty; `Escape` closes | `"Ultrabook"` showed 1 card; `"nonexistent-xyz"` showed `"No products found"`; `Escape` closed bar and restored 9 cards | **PASS** |
| **Hero: `Shop new arrivals`** | Resets filter and scrolls to `#products-section` | Scrolled to `#products-section` showing all 9 products | **PASS** |
| **Hero: `See deals`** | Switches to `#deals` and scrolls to `#products-section` | Updated hash to `#deals` and filtered to 4 deal products | **PASS** |
| **Product Cards (9 items)** | Clicking opens Product Detail modal; `"From ₹[PRICE]"` displayed | Opened modal with specs; kept `"From ₹[PRICE]"` placeholder | **PASS** |
| **Card `Add to cart` Buttons** | Adds 1 unit to cart, updates badge, persists in `localStorage` | Incremented badge and saved to `technest_cart` | **PASS** |
| **Detail Modal `Add to cart`** | Adds product and opens Cart drawer | Added item and opened Cart drawer (`badge = 1`) | **PASS** |
| **Detail Modal `Ask the assistant about this`** | Closes modal, opens chat with product name prefilled | Closed modal, opened chat, prefilled `"Tell me about <product>"` | **PASS** |
| **Detail Modal Close (`X` / `Escape`)** | Traps focus, closes on `Escape`, returns focus to card | Closed cleanly and restored focus | **PASS** |
| **Cart Icon Button + Badge** | Shows item count and opens Cart drawer | Displayed live count (`1`, `2`) and opened drawer | **PASS** |
| **Cart `−` / `+` Quantity Buttons** | Adjusts qty (min 1), updates `"Demo price"` line & order total | `+` updated qty/badge from `1` to `2`; persisted after page reload | **PASS** |
| **Cart `Remove` & Empty State** | Removes item; empty state shows `"Your cart is empty"` + `"Continue shopping"` | Empty state rendered `"Your cart is empty"` and `"Continue shopping"` button | **PASS** |
| **Checkout Form Validation** | Inline error messages on blank/invalid name, email, address | Blank submit showed `"Please enter your name."` inline | **PASS** |
| **Checkout Submit (`Place demo order`)** | Generates `TN-XXXXXX` order ID, shows `"Demo store, no real payment"`, saves to `localStorage` | Generated `TN-XXXXXX`, displayed `"Demo store, no real payment"`, cleared cart | **PASS** |
| **Footer: `Track order`** | Finds saved `TN-XXXXXX` orders; unknown IDs show `"Order not found"` | Invalid `TN-000000` showed `"Order not found"`; valid order ID displayed status | **PASS** |
| **Footer: `Shipping`, `Returns and refunds`, `Warranty`, `Contact`** | Opens policy modal with `business_info.md` text & `[PLACEHOLDER]` values | Opened focus-trapped modal; Contact showed `[SUPPORT EMAIL]`, `[PHONE]`, `[HOURS]`; `Escape` closed | **PASS** |
| **Chat Launcher & 5s Nudge** | Opens chat, hides 5s nudge, focuses input; `Escape` / `X` closes & returns focus | Opened `380×620px` desktop dialog, focused input, `Escape` closed | **PASS** |
| **Chat `sessionStorage` & `New chat`** | Preserves conversation on reload; `New chat` clears it | Preserved order message across reload; `New chat` reset to greeting | **PASS** |
| **Chat Input (500 char limit + counter)** | `Enter`/Send submits; disabled when empty/pending; counter shown near limit | Disabled when empty; `Enter` submitted cleanly | **PASS** |
| **Chat Quick Replies & Feedback** | Quick replies send & disappear; 👍/👎 saves feedback once | `[Returns]` → `"Source: Returns"`; 👍 showed `"Thanks, your feedback was saved."` | **PASS** |
| **Chat `"Talk to human"`** | Shows contact message with working `mailto:` and `tel:` links | Rendered `a[href^="mailto:"]` and `a[href^="tel:"]` links | **PASS** |
| **Chat `"Track my order"`** | Checks saved `localStorage` orders and replies with status or not-found | Entering `TN-XXXXXX` returned saved demo order status | **PASS** |
| **Chat In-Chat Product Card `Add to cart`** | Renders compact product card on product query with working `Add to cart` | Asking `"show me laptops"` rendered card; clicking `Add to cart` updated badge to `1` | **PASS** |
| **Chat Cart Details Lookup** | Reads live `localStorage` / store cart and reports items, qty, and demo total | Asking `"what is in my cart"` replied with `1 item(s)`, `Ultrabook 14`, and `Demo Order Total` | **PASS** |
| **Mobile `390×844` Layout** | Zero horizontal overflow; full-screen chat (`100% × 100dvh`); `44px+` touch targets | `scrollWidth <= clientWidth` (no overflow); chat height `844px` | **PASS** |

## Automated Playwright Run

```text
Command: .venv\Scripts\python.exe tests\e2e\test_store_and_chat.py
Result:  ALL 10 PLAYWRIGHT E2E FLOWS PASSED (0 console errors/warnings)
```
