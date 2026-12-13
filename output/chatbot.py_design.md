```markdown
# Detailed Design: Interactive Travel Itinerary Planner Module

This document outlines the detailed design for a Python module, `travel_planner_module.py`, implementing an interactive travel itinerary planner. The module will encapsulate all functionality, including user input, itinerary generation and optimization, and markdown conversion, within a single file.

---

## Module: `travel_planner_module.py`

This module will contain the following classes and their respective methods:

### Class: `TravelPlanner`
The main orchestrator class responsible for managing the overall flow of the application. It handles user interactions, delegates tasks to other classes for itinerary generation, optimization, and saving, and controls the planning loop.

#### Methods:

*   `__init__(self)`
    *   **Purpose**: Initializes the `TravelPlanner` instance.
    *   **Functionality**: Sets up internal state variables, such as `self.current_itinerary` (stores the active itinerary) and `self.user_country`, `self.user_budget`.
    *   **Returns**: None.

*   `run(self)`
    *   **Purpose**: Starts and manages the interactive travel planning process.
    *   **Functionality**:
        1.  Prints a welcome message.
        2.  Calls `_get_user_initial_input()` to get the user's desired country and budget.
        3.  Calls `_generate_initial_itinerary()` to create the first version of the travel plan.
        4.  Enters a loop:
            *   Calls `_present_itinerary()` to display the current plan.
            *   Calls `_get_user_satisfaction()` to ask if the user is satisfied.
            *   If not satisfied, calls `_get_optimization_feedback()` to collect feedback and then `_optimize_itinerary()` to adjust the plan.
            *   Continues loop until user is satisfied.
        5.  Once satisfied, calls `_confirm_and_save()` to finalize and save the itinerary.
        6.  Prints a farewell message.
    *   **Returns**: None.

*   `_get_user_initial_input(self) -> tuple[str, float]`
    *   **Purpose**: Prompts the user to enter their desired travel country and budget.
    *   **Functionality**:
        1.  Asks the user "Which country would you like to travel to?".
        2.  Asks "What is your budget for traveling to [country]?".
        3.  Includes input validation to ensure the budget is a positive number.
    *   **Returns**: `tuple[str, float]` - A tuple containing the country name (string) and the budget (float).

*   `_generate_initial_itinerary(self, country: str, budget: float) -> "Itinerary"`
    *   **Purpose**: Creates the first draft of the travel itinerary based on the user's country and budget.
    *   **Functionality**:
        1.  Instantiates an `Itinerary` object with the provided `country` and `budget`.
        2.  Instantiates a `BudgetManager` with the total budget.
        3.  *Placeholder for Planning Logic*: Simulates the process of adding tourist places, accommodation (stay), food options, and travel schemes. This would involve internal heuristics or fetching data (e.g., from a database/API) about attractions, hotels, restaurants, and transport for the specified country. For the design, it will add mock components.
        4.  Recalculates the total cost of the itinerary.
    *   **Args**:
        *   `country` (str): The chosen travel country.
        *   `budget` (float): The user's total budget.
    *   **Returns**: `Itinerary` - An `Itinerary` object representing the initial travel plan.

*   `_present_itinerary(self, itinerary: "Itinerary")`
    *   **Purpose**: Displays the current itinerary details to the user in a clear, readable format.
    *   **Functionality**:
        1.  Prints a formatted header for the itinerary.
        2.  Utilizes the `Itinerary` object's `__str__` method to print its contents.
        3.  Displays the total estimated cost and remaining budget.
    *   **Args**:
        *   `itinerary` (`Itinerary`): The `Itinerary` object to be displayed.
    *   **Returns**: None.

*   `_get_user_satisfaction(self) -> bool`
    *   **Purpose**: Prompts the user to confirm if they are satisfied with the current itinerary.
    *   **Functionality**:
        1.  Asks "Are you satisfied with this plan? (yes/no):".
        2.  Validates user input to ensure it's 'yes' or 'no'.
    *   **Returns**: `bool` - `True` if the user is satisfied, `False` otherwise.

*   `_get_optimization_feedback(self) -> str`
    *   **Purpose**: Collects specific feedback from the user on what aspects of the plan need optimization.
    *   **Functionality**:
        1.  Asks "What would you like to change or optimize? (e.g., 'reduce hotel cost', 'add more sightseeing'):".
    *   **Returns**: `str` - The user's feedback as a string.

*   `_optimize_itinerary(self, itinerary: "Itinerary", feedback: str) -> "Itinerary"`
    *   **Purpose**: Delegates the optimization of the itinerary to the `ItineraryOptimizer` class.
    *   **Functionality**:
        1.  Instantiates `ItineraryOptimizer`.
        2.  Calls the optimizer's `optimize()` method with the current itinerary and user feedback.
    *   **Args**:
        *   `itinerary` (`Itinerary`): The current `Itinerary` object.
        *   `feedback` (str): User's feedback for optimization.
    *   **Returns**: `Itinerary` - An optimized `Itinerary` object.

*   `_confirm_and_save(self, itinerary: "Itinerary")`
    *   **Purpose**: Confirms the final plan with the user and saves it as a markdown file.
    *   **Functionality**:
        1.  Prints a confirmation message.
        2.  Instantiates `MarkdownConverter`.
        3.  Calls the converter's `convert()` method to get markdown content.
        4.  Generates a filename based on the country.
        5.  Calls the converter's `save_to_file()` method to write the markdown to a file.
    *   **Args**:
        *   `itinerary` (`Itinerary`): The final `Itinerary` object.
    *   **Returns**: None.

### Class: `Itinerary`
Represents a single travel plan, encapsulating all its components like tourist places, accommodation, food, and travel schemes. It also manages the total cost.

#### Attributes:

*   `country` (str): The country for which the itinerary is planned.
*   `budget` (float): The total budget allocated for this itinerary.
*   `components` (dict): A dictionary categorizing itinerary items (e.g., `{"stay": [...], "food": [...], "travel": [...], "place": [...]}`). Each category holds a list of dictionaries, where each dictionary represents a specific item (e.g., `{'name': 'Hotel ABC', 'cost': 100, 'days': 3}`).
*   `_total_cost` (float): A private attribute storing the calculated total cost of all components.

#### Methods:

*   `__init__(self, country: str, budget: float)`
    *   **Purpose**: Initializes an `Itinerary` object.
    *   **Functionality**: Sets the country and budget, and initializes the `components` dictionary with empty lists for predefined categories (`stay`, `food`, `travel`, `place`, `other`).
    *   **Args**:
        *   `country` (str): The country for this itinerary.
        *   `budget` (float): The total budget for this itinerary.
    *   **Returns**: None.

*   `add_component(self, component_type: str, details: dict)`
    *   **Purpose**: Adds a new component (e.g., a hotel, a restaurant, a sightseeing spot) to the itinerary.
    *   **Functionality**: Appends the `details` dictionary to the appropriate list within the `components` dictionary based on `component_type`. It also triggers `recalculate_total_cost()`.
    *   **Args**:
        *   `component_type` (str): The type of component (e.g., 'stay', 'food', 'travel', 'place').
        *   `details` (dict): A dictionary containing specifics of the component, *must* include a 'cost' key (e.g., `{'name': 'Grand Hotel', 'cost': 250, 'nights': 3}`).
    *   **Raises**: `ValueError` if 'cost' key is missing.
    *   **Returns**: None.

*   `remove_component(self, component_type: str, name: str) -> bool`
    *   **Purpose**: Removes a component from the itinerary by its type and name.
    *   **Functionality**: Iterates through components of the specified type and removes the one matching the `name`. Recalculates total cost.
    *   **Args**:
        *   `component_type` (str): The type of component (e.g., 'stay').
        *   `name` (str): The `name` of the component to remove.
    *   **Returns**: `bool` - `True` if the component was found and removed, `False` otherwise.

*   `update_component(self, component_type: str, name: str, new_details: dict) -> bool`
    *   **Purpose**: Updates the details of an existing component.
    *   **Functionality**: Finds the component by `type` and `name`, then merges `new_details` into its existing dictionary. Recalculates total cost.
    *   **Args**:
        *   `component_type` (str): The type of component.
        *   `name` (str): The `name` of the component to update.
        *   `new_details` (dict): A dictionary of new key-value pairs to update or add.
    *   **Returns**: `bool` - `True` if the component was found and updated, `False` otherwise.

*   `get_components(self, component_type: str = None) -> list[dict]`
    *   **Purpose**: Retrieves all components or components of a specific type.
    *   **Functionality**: If `component_type` is specified, returns the list of components for that type. Otherwise, returns a flattened list of all components across all types.
    *   **Args**:
        *   `component_type` (str, optional): The type of component to retrieve. Defaults to `None` for all components.
    *   **Returns**: `list[dict]` - A list of dictionaries, each representing a component.

*   `recalculate_total_cost(self)`
    *   **Purpose**: Recomputes the total cost of all components in the itinerary.
    *   **Functionality**: Iterates through all components and sums their 'cost' values, updating `self._total_cost`.
    *   **Returns**: None.

*   `calculate_total_cost(self) -> float`
    *   **Purpose**: Returns the cached total cost of the itinerary.
    *   **Functionality**: Returns the value of `self._total_cost`.
    *   **Returns**: `float` - The total estimated cost.

*   `__str__(self) -> str`
    *   **Purpose**: Provides a user-friendly string representation of the itinerary for display.
    *   **Functionality**: Formats the `components` into a readable string, grouped by type, showing names, costs, and other details.
    *   **Returns**: `str` - A formatted string of the itinerary.

*   `to_dict(self) -> dict`
    *   **Purpose**: Converts the `Itinerary` object to a dictionary, useful for serialization (e.g., saving to JSON).
    *   **Functionality**: Returns a dictionary containing `country`, `budget`, `components`, and `_total_cost`.
    *   **Returns**: `dict` - A dictionary representation of the itinerary.

*   `from_dict(data: dict) -> "Itinerary"` (Static Method)
    *   **Purpose**: Creates an `Itinerary` object from a dictionary representation.
    *   **Functionality**: Takes a dictionary (e.g., loaded from JSON) and reconstructs an `Itinerary` object.
    *   **Args**:
        *   `data` (dict): A dictionary representation of an itinerary.
    *   **Returns**: `Itinerary` - A new `Itinerary` object.

### Class: `BudgetManager`
Manages the financial aspects of the itinerary, tracking the total budget, allocated expenses, and remaining funds.

#### Attributes:

*   `total_budget` (float): The initial budget set by the user.
*   `_spent_budget` (float): A private attribute tracking the accumulated cost of itinerary components.

#### Methods:

*   `__init__(self, total_budget: float)`
    *   **Purpose**: Initializes the `BudgetManager`.
    *   **Functionality**: Sets the `total_budget` and initializes `_spent_budget` to 0.0.
    *   **Args**:
        *   `total_budget` (float): The total available budget.
    *   **Returns**: None.

*   `get_remaining_budget(self) -> float`
    *   **Purpose**: Calculates and returns the current remaining budget.
    *   **Functionality**: Subtracts `_spent_budget` from `total_budget`.
    *   **Returns**: `float` - The amount of budget still available.

*   `update_spent_budget(self, cost: float)`
    *   **Purpose**: Adjusts the `_spent_budget` by adding a new cost.
    *   **Functionality**: Increments `_spent_budget` by the provided `cost`. Ensures `_spent_budget` does not go below zero.
    *   **Args**:
        *   `cost` (float): The amount to add to the spent budget.
    *   **Returns**: None.

*   `can_afford(self, cost: float) -> bool`
    *   **Purpose**: Checks if a given cost can be accommodated within the remaining budget.
    *   **Functionality**: Compares the `cost` with the `get_remaining_budget()`.
    *   **Args**:
        *   `cost` (float): The cost to check.
    *   **Returns**: `bool` - `True` if affordable, `False` otherwise.

### Class: `ItineraryOptimizer`
Contains the "intelligence" for modifying an itinerary based on user feedback. It aims to make the plan more suitable to the user's preferences or budget constraints.

#### Methods:

*   `optimize(self, itinerary: "Itinerary", feedback: str) -> "Itinerary"`
    *   **Purpose**: Takes an existing itinerary and user feedback, then returns an optimized version.
    *   **Functionality**:
        1.  Creates a deep copy of the `Itinerary` to work on, ensuring the original is not altered until confirmed.
        2.  *Optimization Logic (Rule-based/Heuristic)*: Parses the `feedback` string (e.g., "reduce hotel cost", "add more sightseeing", "cheaper travel").
        3.  Based on the parsed feedback, it modifies components within the `optimized_itinerary`:
            *   **Reduce Hotel Cost**: Finds the most expensive 'stay' component and reduces its cost (e.g., by a percentage or to a predefined 'budget' option).
            *   **Add More Sightseeing**: Adds a new, potentially free or low-cost 'place' component if the current number of places is below a threshold.
            *   **Cheaper Travel**: Finds the most expensive 'travel' component and suggests a cheaper alternative (e.g., public transport instead of taxi/train).
            *   **Reduce Food Cost**: Finds an expensive 'food' component and suggests cheaper dining options.
            *   **General Budget Overrun**: If feedback is generic or plan is over budget, apply a small percentage reduction across various components.
        4.  Recalculates the total cost of the optimized itinerary.
        5.  Provides feedback on whether the optimization was successful or if the plan is still over budget.
    *   **Args**:
        *   `itinerary` (`Itinerary`): The current `Itinerary` object to optimize.
        *   `feedback` (str): The user's specific feedback for optimization.
    *   **Returns**: `Itinerary` - A new `Itinerary` object with optimizations applied.

### Class: `MarkdownConverter`
Responsible for converting the final `Itinerary` object into a human-readable markdown string and saving it to a file.

#### Methods:

*   `convert(self, itinerary: "Itinerary") -> str`
    *   **Purpose**: Transforms an `Itinerary` object into a markdown-formatted string.
    *   **Functionality**:
        1.  Generates a main heading for the itinerary, including the country name.
        2.  Creates a "Budget Overview" section with original budget, total estimated cost, and remaining budget.
        3.  Iterates through each `component_type` (stay, food, travel, place) in the itinerary.
        4.  For each component, it formats its name, cost, and other details as markdown list items.
        5.  Adds a "Notes" section with disclaimers.
    *   **Args**:
        *   `itinerary` (`Itinerary`): The `Itinerary` object to convert.
    *   **Returns**: `str` - A complete markdown string representing the itinerary.

*   `save_to_file(self, markdown_content: str, filename: str)`
    *   **Purpose**: Writes the generated markdown content to a specified file.
    *   **Functionality**:
        1.  Opens a file with the given `filename` in write mode (`"w"`).
        2.  Writes the `markdown_content` to the file.
        3.  Includes error handling for file operations.
    *   **Args**:
        *   `markdown_content` (str): The markdown string to save.
        *   `filename` (str): The name of the file to save to (e.g., `my_itinerary.md`).
    *   **Returns**: None.

---

### Module Execution (`if __name__ == "__main__":`)
The module will include a standard Python entry point to allow it to be run directly:

*   **Functionality**:
    1.  Checks if the script is being run as the main program.
    2.  If so, it instantiates `TravelPlanner`.
    3.  Calls the `run()` method of the `TravelPlanner` to start the application.

```python
# Conceptual structure of travel_planner_module.py

import json # For potential future data persistence
import textwrap # For better text formatting if needed

# === Class: TravelPlanner ===
class TravelPlanner:
    def __init__(self):
        # ... initialization ...

    def run(self):
        # ... main application loop ...

    def _get_user_initial_input(self) -> tuple[str, float]:
        # ... user input for country and budget ...

    def _generate_initial_itinerary(self, country: str, budget: float) -> "Itinerary":
        # ... creates initial plan ...

    def _present_itinerary(self, itinerary: "Itinerary"):
        # ... displays itinerary ...

    def _get_user_satisfaction(self) -> bool:
        # ... asks for satisfaction ...

    def _get_optimization_feedback(self) -> str:
        # ... asks for optimization feedback ...

    def _optimize_itinerary(self, itinerary: "Itinerary", feedback: str) -> "Itinerary":
        # ... delegates to ItineraryOptimizer ...

    def _confirm_and_save(self, itinerary: "Itinerary"):
        # ... delegates to MarkdownConverter ...


# === Class: Itinerary ===
class Itinerary:
    def __init__(self, country: str, budget: float):
        # ... initialization ...

    def add_component(self, component_type: str, details: dict):
        # ... adds a component ...

    def remove_component(self, component_type: str, name: str) -> bool:
        # ... removes a component ...
        
    def update_component(self, component_type: str, name: str, new_details: dict) -> bool:
        # ... updates a component ...

    def get_components(self, component_type: str = None) -> list[dict]:
        # ... retrieves components ...

    def recalculate_total_cost(self):
        # ... recalculates total cost ...

    def calculate_total_cost(self) -> float:
        # ... returns total cost ...

    def __str__(self) -> str:
        # ... string representation for display ...

    def to_dict(self) -> dict:
        # ... converts to dictionary ...

    @staticmethod
    def from_dict(data: dict) -> "Itinerary":
        # ... creates from dictionary ...


# === Class: BudgetManager ===
class BudgetManager:
    def __init__(self, total_budget: float):
        # ... initialization ...

    def get_remaining_budget(self) -> float:
        # ... returns remaining budget ...

    def update_spent_budget(self, cost: float):
        # ... updates spent budget ...

    def can_afford(self, cost: float) -> bool:
        # ... checks affordability ...


# === Class: ItineraryOptimizer ===
class ItineraryOptimizer:
    def optimize(self, itinerary: "Itinerary", feedback: str) -> "Itinerary":
        # ... applies optimization logic ...


# === Class: MarkdownConverter ===
class MarkdownConverter:
    def convert(self, itinerary: "Itinerary") -> str:
        # ... converts itinerary to markdown string ...

    def save_to_file(self, markdown_content: str, filename: str):
        # ... saves markdown to file ...


# === Module Entry Point ===
if __name__ == "__main__":
    planner = TravelPlanner()
    planner.run()

```
```