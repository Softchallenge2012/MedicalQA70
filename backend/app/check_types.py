from openai.types.responses.web_search_tool import Filters
from openai.types.responses.web_search_tool_param import UserLocation
from pydantic import BaseModel
import inspect

print(f"Filters type: {Filters}")
print(f"Is Filters subclass of BaseModel? {issubclass(Filters, BaseModel) if inspect.isclass(Filters) else 'Not a class'}")

print(f"UserLocation type: {UserLocation}")
print(f"Is UserLocation subclass of BaseModel? {issubclass(UserLocation, BaseModel) if inspect.isclass(UserLocation) else 'Not a class'}")

try:
    f = Filters(allowed_domains=["example.com"])
    print(f"Instantiated Filters: {type(f)}")
    print(f"Does it have model_dump? {hasattr(f, 'model_dump')}")
except Exception as e:
    print(f"Instantiation failed: {e}")
