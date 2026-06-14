"""Token-authenticated endpoint example.

Run with::

    uv run hypercorn examples.auth:app

Then::

    curl -H "Authorization: Bearer secret-token-1" http://127.0.0.1:8000/me
"""

from quart_httpauth import HTTPTokenAuth

from apiquart import APIQuart, BaseModel

app = APIQuart(__name__, title="Auth API", version="1.0.0")
auth = HTTPTokenAuth(scheme="Bearer")

tokens = {"secret-token-1": "john"}


class UserOut(BaseModel):
    user: str


@auth.verify_token
async def verify_token(token):
    return tokens.get(token)


@app.get("/me")
@app.auth_required(auth)
@app.output(UserOut)
async def me():
    """Return the authenticated user."""
    return {"user": auth.current_user()}


if __name__ == "__main__":
    app.run()
