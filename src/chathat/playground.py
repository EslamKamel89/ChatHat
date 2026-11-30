# This file is used for experimentation and testing purposes
"""
python src/chathat/playground.py
docker compose -f compose.yaml -f compose.dev.yaml exec api python src/chathat/playground.py

"""

from typing import TypeVar

import anyio

from chathat.auth.schemas.sessions import Credentials, Registration


async def main():
    T = TypeVar("T", bound=Credentials)

    def parse(schema: type[T], data: dict[str, str]) -> T:
        return schema.model_validate(data)

    data = {
        "email": "owner@example.com",
        "password": "fictional North Studio password",
    }
    login = parse(Credentials, data)
    signup = parse(Registration, {**data, "organization_name": "North Studio"})
    print(type(login).__name__, login.email)
    print(type(signup).__name__, signup.organization_name)


if __name__ == "__main__":
    print("Running playground...\n")
    anyio.run(main)
    print("\nPlayground finished..")
