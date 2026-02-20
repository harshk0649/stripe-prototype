# Stripe Connect Marketplace Prototype

## Prerequisites
- Python 3.11+
- Stripe Account (Test Mode)

## Setup

1. **Clone/Navigate to the project:**
   ```bash
   cd "c:/Users/sa/Desktop/Projects/prod project/stripe"
   ```

2. **Create Virtual Environment:**
   ```bash
   python -m venv venv
   .\venv\Scripts\activate
   ```

3. **Install Dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Environment Variables:**
   - Rename `.env.example` to `.env`
   - Fill in your Stripe keys:
     - `STRIPE_SECRET_KEY`: from Stripe Dashboard -> Developers -> API keys
     - `STRIPE_WEBHOOK_SECRET`: from Stripe CLI (see below) or Dashboard
     - `PLATFORM_COMMISSION_PERCENT`: Default is 40

5. **Database Migration:**
   ```bash
   python manage.py makemigrations connect_api
   python manage.py migrate
   ```

6. **Create Superuser (Optional, for Admin):**
   ```bash
   python manage.py createsuperuser
   ```

## Running the Project

1. **Start Django Server:**
   ```bash
   python manage.py runserver
   ```

2. **Listen for Webhooks:**
   Download Stripe CLI and login, then run:
   ```bash
   stripe listen --forward-to localhost:8000/api/stripe/webhook/
   ```
   **Copy the webhook signing secret (whsec_...) to your `.env` file.**

## Testing with cURL / Postman

### 1. Create Provider & Get Onboarding Link
```bash
curl -X POST http://localhost:8000/api/providers/create-stripe-account/ \
     -H "Content-Type: application/json" \
     -d "{\"email\": \"provider@example.com\"}"
```
- Open the returned `onboarding_url` in a browser to complete Stripe Express onboarding (use test data).
- **Note the ID of the created User.** You can check via Admin panel or assume ID=1 if it's the first user.

### 2. Create Client User (Manual Step for Prototype)
Ideally, you'd have an endpoint, but you can use `createsuperuser` or shell:
```bash
python manage.py shell
>>> from connect_api.models import User
>>> User.objects.create(email="client@example.com", role="client")
<User: client@example.com (client)>
```
**Note the Client ID.**

### 3. Create Checkout Session
```bash
curl -X POST http://localhost:8000/api/payments/create-checkout-session/ \
     -H "Content-Type: application/json" \
     -d "{\"provider_id\": 1, \"client_id\": 2, \"amount\": 1000}"
```
- `amount` is in cents (1000 = $10.00).
- Open the returned `checkout_url`.
- Pay with a test card (4242...).

### 4. Verify Payment
- Check server logs for webhook `checkout.session.completed`.
- Check Django Admin: Payment should be `paid`.
- Check Stripe Dashboard (Connect -> Transfers): You should see the split payment (60% to provider, 40% to platform).

