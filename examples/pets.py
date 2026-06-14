"""A minimal Pets API.

Run with::

    uv run hypercorn examples.pets:app

Then visit ``/docs`` (try ``?ui=redoc``, ``?ui=rapidoc``, ``?ui=elements``) and
``/openapi.json``. Print the spec with::

    uv run quart --app examples.pets:app spec
"""

from apiquart import APIQuart, BaseModel, EmptyModel, abort

app = APIQuart(__name__, title="Pets API", version="1.0.0")


class PetIn(BaseModel):
    name: str
    category: str = "other"


class PetOut(PetIn):
    id: int


pets: dict[int, dict] = {}


@app.post("/pets")
@app.input(PetIn, arg_name="pet")
@app.output(PetOut, status_code=201)
async def create_pet(pet):
    """Create a new pet."""
    pet_id = len(pets) + 1
    pets[pet_id] = {"id": pet_id, **pet.model_dump()}
    return pets[pet_id]


@app.get("/pets/<int:pet_id>")
@app.output(PetOut)
async def get_pet(pet_id):
    """Fetch a single pet by id."""
    if pet_id not in pets:
        abort(404, message="Pet not found")
    return pets[pet_id]


@app.delete("/pets/<int:pet_id>")
@app.output(EmptyModel, status_code=204)
async def delete_pet(pet_id):
    """Delete a pet."""
    pets.pop(pet_id, None)
    return ""


if __name__ == "__main__":
    app.run()
