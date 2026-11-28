"""Sign-in, refresh, sign-out and MFA endpoints (transport only; logic in the auth domain)."""

from fastapi import APIRouter, Request, Response, status

from app.domains.auth.dependencies import AuthServiceDep, PrincipalDep, client_ip
from app.domains.auth.schemas import (
    OtpRequest,
    OtpRequestAccepted,
    OtpSignIn,
    PasswordRegistration,
    PasswordSignIn,
    RefreshRequest,
    TokenPair,
    TotpCode,
    TotpSetup,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/otp/request", status_code=status.HTTP_202_ACCEPTED)
async def request_otp(
    body: OtpRequest, request: Request, service: AuthServiceDep
) -> OtpRequestAccepted:
    """Send a sign-in code by SMS. The answer is the same whether or not the number is known."""
    await service.request_otp(body.phone, client_ip(request))
    return OtpRequestAccepted()


@router.post("/otp/verify")
async def sign_in_with_otp(body: OtpSignIn, request: Request, service: AuthServiceDep) -> TokenPair:
    """Sign in (or sign up) with the code; opens a device session. Sign-up needs the birth
    year, and adults only (18+) can create an account."""
    return await service.sign_in_with_otp(
        body.phone,
        body.code,
        body.device,
        client_ip(request),
        birth_year=body.birth_year,
        confirms_adult=body.confirms_adult,
    )


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    body: PasswordRegistration, request: Request, service: AuthServiceDep
) -> TokenPair:
    """Create an account with email and password (adults 18+ only); opens a device
    session."""
    return await service.register(
        body.email,
        body.password,
        body.device,
        client_ip(request),
        birth_year=body.birth_year,
        confirms_adult=body.confirms_adult,
    )


@router.post("/login")
async def sign_in_with_password(
    body: PasswordSignIn, request: Request, service: AuthServiceDep
) -> TokenPair:
    """Sign in with email and password; opens a device session."""
    return await service.sign_in_with_password(
        body.email, body.password, body.device, client_ip(request)
    )


@router.post("/refresh")
async def refresh(body: RefreshRequest, request: Request, service: AuthServiceDep) -> TokenPair:
    """Rotate the refresh token. Reusing an old one ends the session."""
    return await service.refresh(body.refresh_token, client_ip(request))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def sign_out(principal: PrincipalDep, service: AuthServiceDep) -> Response:
    """End the current device session."""
    await service.sign_out(principal)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/mfa/totp/setup")
async def totp_setup(principal: PrincipalDep, service: AuthServiceDep) -> TotpSetup:
    """Start authenticator-app enrolment; confirm it with a first code."""
    return await service.totp_setup(principal)


@router.post("/mfa/totp/verify", status_code=status.HTTP_204_NO_CONTENT)
async def totp_verify(body: TotpCode, principal: PrincipalDep, service: AuthServiceDep) -> Response:
    """Confirm enrolment, or prove MFA for this session."""
    await service.totp_verify(principal, body.code)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
