"""Routes for accounts. Having one is optional: guests can use everything except saved CVs."""

from typing import Annotated

from fastapi import APIRouter, Body, Request, Response

from app.api import examples
from app.api.dependencies import Accounts, Service, Session, SignedInUser
from app.api.routes import errors, shows
from app.schemas import Account, Credentials, NewAccount, SavedSession, SignedIn

router = APIRouter(prefix="/api/v1", tags=["Account"], responses=errors(429))


def limit_guessing(request: Request, email: str) -> None:
    """Count a try for the visitor and for the email, so neither many emails nor many addresses help."""
    limiter = request.app.state.login_limiter
    limiter.check(f"address {request.client.host if request.client else 'unknown'}")
    limiter.check(f"email {email.strip().lower()}")


@router.post("/account", status_code=201, response_model=SignedIn, summary="Create an account", responses=shows(examples.SIGNED_IN, 201) | errors(400, 409, 422))
async def sign_up(body: Annotated[NewAccount, Body(openapi_examples=examples.CREDENTIALS)], request: Request, accounts: Accounts) -> SignedIn:
    """Create an account and return a login token (JWT). Only a hash of the password is stored."""
    limit_guessing(request, body.email)
    return await accounts.sign_up(body.email, body.password)


@router.post("/account/login", response_model=SignedIn, summary="Sign in", responses=shows(examples.SIGNED_IN) | errors(401, 422))
async def sign_in(body: Annotated[Credentials, Body(openapi_examples=examples.CREDENTIALS)], request: Request, accounts: Accounts) -> SignedIn:
    """Return a login token (JWT). Send it as "Authorization: Bearer <access_token>"."""
    limit_guessing(request, body.email)
    return await accounts.sign_in(body.email, body.password)


@router.get("/account", response_model=Account, summary="Who is signed in", responses=shows(examples.ACCOUNT) | errors(401))
async def read_account(user_id: SignedInUser, accounts: Accounts) -> Account:
    """Return the email of the signed-in user."""
    return await accounts.account(user_id)


@router.get("/account/sessions", response_model=list[SavedSession], summary="List my CVs", responses=shows(examples.SAVED_SESSIONS) | errors(401))
async def list_saved_sessions(user_id: SignedInUser, accounts: Accounts) -> list[SavedSession]:
    """List the CVs in the signed-in user's account, newest first."""
    return await accounts.sessions(user_id)


@router.put("/sessions/{session_id}/owner", status_code=204, summary="Save a CV to my account", responses=errors(401, 404))
async def save_to_account(user_id: SignedInUser, session: Session, service: Service, accounts: Accounts) -> Response:
    """Move a session that was started as a guest into the account. Afterwards only this user can open it."""
    await accounts.account(user_id)  # the account may have been deleted
    await service.save_to_account(session.id, user_id)
    return Response(status_code=204)


@router.delete("/account", status_code=204, summary="Delete my account", responses=errors(401))
async def delete_account(user_id: SignedInUser, accounts: Accounts, service: Service) -> Response:
    """Delete the account and every CV in it."""
    await accounts.account(user_id)
    await service.delete_account(user_id)
    return Response(status_code=204)
