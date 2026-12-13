```markdown
# Travel Planner Module Design

This document details the technical design for a single Python module, `travel_planner.py`, which provides functionality for planning, optimizing, and exporting travel itineraries based on user preferences and budget. The design is deterministic and implementation-ready, explicitly defining all classes, methods, parameters, return types, and data schemas.

## Module: `travel_planner.py`

### 1. Class: `TravelPlanner`

The `TravelPlanner` class encapsulates the core logic for managing the travel itinerary planning process.

#### 1.1. Internal State Variables

*   `_country: Optional[str]`
    *   Stores the target travel country provided by the user. Initialized to `None`.
*   `_budget: Optional[float]`
    *   Stores the user's allocated budget. Initialized to `None`.
*   `_current_itinerary: Optional[dict]`
    *   Stores the currently generated or optimized travel itinerary using the `ItinerarySchema` format. Initialized to `None`.
*   `_feedback_history: List[str]`
    *   A list to keep track of user feedback provided for optimization requests. Initialized as an empty list.

#### 1.2. Method Definitions

##### `__init__(self)`
*   **Description:** Initializes a new `TravelPlanner` instance with an empty state.
*   **Parameters:** None
*   **Returns:** `None`

##### `set_user_preferences(self, country: str, budget: float) -> None`
*   **Description:** Sets the user's preferred travel country and budget. This must be called before planning an itinerary.
*   **Parameters:**
    *   `country: str` - The country the user wants to travel to (e.g., "France", "Japan").
    *   `budget: float` - The maximum budget allocated by the user for the trip.
*   **Returns:** `None`

##### `plan_itinerary(self) -> dict`
*   **Description:** Generates an initial travel itinerary based on the set country and budget. It leverages internal helper methods to fetch and suggest various itinerary components (attractions, accommodation, food, transportation) and stores it in `_current_itinerary`.
*   **Parameters:** None
*   **Returns:** `dict` - The initial itinerary adhering to the `ItinerarySchema`.
*   **Raises:** `ValueError` if `_country` or `_budget` are not set.

##### `get_current_itinerary(self) -> Optional[dict]`
*   **Description:** Retrieves the most recently planned or optimized itinerary.
*   **Parameters:** None
*   **Returns:** `Optional[dict]` - The current itinerary following `ItinerarySchema`, or `None` if no itinerary has been planned yet.

##### `optimize_itinerary(self, feedback: str) -> dict`
*   **Description:** Takes user feedback to optimize the existing itinerary. The optimization strategy is deterministic:
    *   If feedback contains "expensive" or "cost", it attempts to suggest cheaper alternatives (e.g., lower-tier accommodation, budget-friendly food, public transport).
    *   If feedback contains "more activities" or "bored", it attempts to add more attractions or free activities.
    *   Otherwise, it attempts a general re-balancing of the itinerary.
    It updates `_current_itinerary` with the optimized plan and adds the feedback to `_feedback_history`.
*   **Parameters:**
    *   `feedback: str` - User's natural language feedback on the current itinerary (e.g., "It's too expensive", "I want more historical places").
*   **Returns:** `dict` - The newly optimized itinerary adhering to the `ItinerarySchema`.
*   **Raises:** `ValueError` if `_current_itinerary` is `None` (no itinerary to optimize).

##### `confirm_itinerary(self) -> str`
*   **Description:** Confirms the current itinerary and generates its markdown representation. This effectively calls the internal markdown generation method.
*   **Parameters:** None
*   **Returns:** `str` - A markdown formatted string of the confirmed itinerary.
*   **Raises:** `ValueError` if `_current_itinerary` is `None` (no itinerary to confirm).

#### 1.3. Private Helper Methods (Internal Logic for `TravelPlanner`)

These methods are designed to encapsulate specific parts of the itinerary planning and optimization logic. They are not intended for direct external use.

##### `_fetch_attractions(self, country: str, budget: float) -> List[dict]`
*   **Description:** Simulates fetching a list of tourist attractions for the given country, potentially filtered by budget constraints.
*   **Parameters:**
    *   `country: str` - The target country.
    *   `budget: float` - The total budget for planning.
*   **Returns:** `List[dict]` - A list of attraction items, each conforming to the `ItineraryItemSchema` with `type: "attraction"`.

##### `_suggest_accommodation(self, country: str, budget: float) -> dict`
*   **Description:** Simulates suggesting suitable accommodation for the given country and budget. It returns the single best suggestion.
*   **Parameters:**
    *   `country: str` - The target country.
    *   `budget: float` - The total budget for planning.
*   **Returns:** `dict` - An accommodation item conforming to the `ItineraryItemSchema` with `type: "accommodation"`.

##### `_suggest_food_options(self, country: str, budget: float) -> List[dict]`
*   **Description:** Simulates suggesting food options (restaurants, local eateries) for the given country and budget.
*   **Parameters:**
    *   `country: str` - The target country.
    *   `budget: float` - The total budget for planning.
*   **Returns:** `List[dict]` - A list of food items, each conforming to the `ItineraryItemSchema` with `type: "food"`.

##### `_suggest_transportation(self, country: str, budget: float) -> List[dict]`
*   **Description:** Simulates suggesting travel schemes (local and inter-city transportation) for the given country and budget.
*   **Parameters:**
    *   `country: str` - The target country.
    *   `budget: float` - The total budget for planning.
*   **Returns:** `List[dict]` - A list of transportation items, each conforming to the `ItineraryItemSchema` with `type: "transportation"`.

##### `_calculate_cost(self, itinerary_plan: dict) -> float`
*   **Description:** Calculates the total estimated cost of all items within a given itinerary plan.
*   **Parameters:**
    *   `itinerary_plan: dict` - An itinerary dictionary conforming to the `ItinerarySchema`.
*   **Returns:** `float` - The sum of `estimated_cost` for all items in `itinerary_plan["itinerary_items"]`.

##### `_generate_markdown_output(self, itinerary_data: dict) -> str`
*   **Description:** Converts a structured itinerary dictionary into a human-readable markdown string.
*   **Parameters:**
    *   `itinerary_data: dict` - An itinerary dictionary conforming to the `ItinerarySchema`.
*   **Returns:** `str` - The markdown representation of the itinerary.

### 2. Data Schemas

This section defines the exact dictionary structures used for passing and storing itinerary data.

#### 2.1. `ItinerarySchema`

This is the top-level schema for the entire travel itinerary.

```python
{
    "country": str,                     # The destination country.
    "budget": float,                    # The user's initial budget.
    "total_estimated_cost": float,      # The calculated total cost of all itinerary items.
    "itinerary_items": List[dict],      # A list of individual itinerary components (see ItineraryItemSchema).
    "summary_notes": str                # General notes or recommendations for the trip.
}
```

#### 2.2. `ItineraryItemSchema`

This schema defines the structure for individual components within the `itinerary_items` list of the `ItinerarySchema`. The `details` field will vary based on the `type` of the item.

```python
{
    "type": Literal["attraction", "accommodation", "food", "transportation"], # Type of itinerary item.
    "name": str,                        # Name of the place, hotel, restaurant, or transport mode.
    "description": str,                 # A brief description of the item.
    "estimated_cost": float,            # The estimated cost for this specific item.
    "details": dict                     # A dictionary containing type-specific details (see below).
}
```

#### 2.3. `ItineraryItemDetailsSchema` (Type-Specific `details` Dictionary)

The structure of the `details` dictionary within `ItineraryItemSchema` will depend on the `type` field.

##### 2.3.1. `type: "attraction"`

```python
{
    "location": str,                    # Specific location or address of the attraction.
    "opening_hours": str,               # E.g., "9 AM - 5 PM", "Daily 10:00-18:00".
    "entry_fee": Optional[float],       # Optional entry fee, use 0.0 for free attractions.
    "recommendation_reason": str        # Why this attraction is recommended.
}
```

##### 2.3.2. `type: "accommodation"`

```python
{
    "address": str,                     # Full address of the accommodation.
    "check_in_date": str,               # Check-in date in YYYY-MM-DD format.
    "check_out_date": str,              # Check-out date in YYYY-MM-DD format.
    "nights": int,                      # Number of nights for the stay.
    "rating": Optional[float],          # E.g., 4.5 out of 5.
    "website": Optional[str]            # Optional URL to the accommodation's website.
}
```

##### 2.3.3. `type: "food"`

```python
{
    "cuisine": str,                     # Type of cuisine (e.g., "Italian", "Local Street Food").
    "address": str,                     # Address of the food establishment.
    "meal_type": Literal["breakfast", "lunch", "dinner", "snack"], # Intended meal type.
    "average_price_per_person": float,  # Estimated average cost per person for a meal.
    "dietary_options": List[str]        # E.g., ["vegetarian", "gluten-free", "vegan"].
}
```

##### 2.3.4. `type: "transportation"`

```python
{
    "mode": Literal["flight", "train", "bus", "car_rental", "local_transit"], # Mode of transport.
    "from_location": str,               # Starting point of the travel.
    "to_location": str,                 # Destination of the travel.
    "travel_time_hours": float,         # Estimated travel time in hours.
    "notes": Optional[str]              # Additional notes (e.g., "economy class", "high-speed train").
}
```
```