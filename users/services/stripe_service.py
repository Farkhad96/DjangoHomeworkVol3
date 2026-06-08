import stripe
from django.conf import settings

stripe.api_key = settings.STRIPE_SECRET_KEY


class StripeServiceError(Exception):
    def __init__(self, message, status_code=400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


def _handle_stripe_error(error):
    if isinstance(error, stripe.error.CardError):
        return StripeServiceError(
            f"Ошибка карты: {error.user_message or str(error)}", 400
        )
    if isinstance(error, stripe.error.InvalidRequestError):
        return StripeServiceError(
            f"Некорректный запрос к Stripe: {error.user_message or str(error)}", 400
        )
    if isinstance(error, stripe.error.AuthenticationError):
        return StripeServiceError(
            "Ошибка аутентификации Stripe. Проверьте STRIPE_SECRET_KEY.", 500
        )
    if isinstance(error, stripe.error.APIConnectionError):
        return StripeServiceError("Не удалось подключиться к Stripe API.", 503)
    if isinstance(error, stripe.error.StripeError):
        return StripeServiceError(
            f"Ошибка Stripe: {error.user_message or str(error)}", 400
        )
    return StripeServiceError(str(error), 500)


def create_product(name, description=""):
    try:
        product = stripe.Product.create(name=name, description=description)
        return {"id": product.id, "name": product.name}
    except stripe.error.StripeError as error:
        raise _handle_stripe_error(error) from error


def create_price(product_id, amount, currency="rub"):
    try:
        price = stripe.Price.create(
            product=product_id,
            unit_amount=int(amount * 100),
            currency=currency,
        )
        return {"id": price.id, "unit_amount": price.unit_amount, "currency": price.currency}
    except stripe.error.StripeError as error:
        raise _handle_stripe_error(error) from error


def create_checkout_session(price_id, success_url, cancel_url):
    try:
        session = stripe.checkout.Session.create(
            payment_method_types=["card"],
            line_items=[{"price": price_id, "quantity": 1}],
            mode="payment",
            success_url=success_url,
            cancel_url=cancel_url,
        )
        return {
            "id": session.id,
            "url": session.url,
            "status": session.status,
        }
    except stripe.error.StripeError as error:
        raise _handle_stripe_error(error) from error


def retrieve_checkout_session(session_id):
    try:
        session = stripe.checkout.Session.retrieve(session_id)
        return {
            "id": session.id,
            "status": session.status,
            "payment_status": session.payment_status,
            "url": session.url,
        }
    except stripe.error.StripeError as error:
        raise _handle_stripe_error(error) from error
