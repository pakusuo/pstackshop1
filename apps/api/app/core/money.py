from typing import Annotated

from pydantic import Field

# Whole Korean won. Integers only, so there is no rounding anywhere.
Won = Annotated[int, Field(ge=0, le=10**12)]
