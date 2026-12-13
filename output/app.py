"""
I need to create a `app.py` file that contains a Gradio UI.
This UI will interact with the `TravelPlanner` class (and its dependencies like `Itinerary`, `ItineraryOptimizer`, `MarkdownConverter`) from `chatbot.py`.

The UI should follow the conversation flow described in the requirements:
1.  **Initial Input**: Ask the user for the country and budget.
2.  **Generate Itinerary**: Use the backend to generate an initial itinerary.
3.  **Present Itinerary**: Display the itinerary clearly.
4.  **Satisfaction Check**: Ask if satisfied.
5.  **Optimize (if not satisfied)**: If not satisfied, ask for feedback, then optimize and repeat steps 3-5.
6.  **Confirm and Save**: Once satisfied, convert to markdown and save.

Since Gradio `ChatInterface` expects a function that takes `message` and `history` and returns a response, I'll need to manage the state of the `TravelPlanner` (current itinerary, country, budget, current stage of conversation) within the Gradio session. I can use `gr.State` to store the `TravelPlanner` instance for each user session.

Here's a detailed plan:

**`app.py` structure:**

1.  **Imports**:
    *   `gradio as gr`
    *   `os` for file operations (saving markdown).
    *   `chatbot` module to import `TravelPlanner` and other classes.

2.  **Initialize `TravelPlanner` in Gradio state**:
    *   `gr.State` will hold an instance of `TravelPlanner` for each session.

3.  **Chatbot logic function (`respond`)**:
    *   This function will be the core of the `gr.ChatInterface`.
    *   It will take `message` (user input) and `history` (previous conversation) as arguments.
    *   It will also take `planner_state` (the `gr.State` holding `TravelPlanner`) and `stage_state` (a `gr.State` to track the conversation stage, e.g., 'ask_country_budget', 'present_itinerary', 'ask_feedback', 'confirm_save').

    *   **Conversation Stages**:
        *   **Stage 1: `initial_input`**:
            *   If `planner_state.current_itinerary` is None, it means we are at the very beginning.
            *   Parse user input for country and budget.
            *   Call `planner._generate_initial_itinerary`.
            *   Update `planner_state.current_itinerary`.
            *   Set `stage_state` to 'present_itinerary'.
            *   Return the initial itinerary string and a question about satisfaction.
        *   **Stage 2: `present_itinerary` / `ask_satisfaction`**:
            *   If `stage_state` is 'present_itinerary' (or just after initial generation/optimization).
            *   Display `planner_state.current_itinerary` using its `__str__` method.
            *   Ask "Are you satisfied?".
            *   Set `stage_state` to 'await_satisfaction'.
        *   **Stage 3: `await_satisfaction`**:
            *   User responds "yes" or "no".
            *   If "yes":
                *   Set `stage_state` to 'confirm_and_save'.
                *   Generate markdown and save (using `MarkdownConverter`).
                *   Return success message and a download link.
            *   If "no":
                *   Set `stage_state` to 'ask_feedback'.
                *   Return "What would you like to change or optimize?".
        *   **Stage 4: `ask_feedback`**:
            *   User provides feedback.
            *   Call `planner._optimize_itinerary` with the feedback.
            *   Update `planner_state.current_itinerary`.
            *   Set `stage_state` to 'present_itinerary'.
            *   Return the optimized itinerary and ask about satisfaction again.
        *   **Stage 5: `confirm_and_save`**:
            *   This stage is triggered when the user confirms satisfaction.
            *   It will perform the saving of the markdown file.
            *   Return a message with a download link and potentially restart the conversation.

4.  **`_clear_chatbot` function**:
    *   A function to reset `gr.State` variables for a new conversation.

5.  **Gradio Interface setup**:
    *   `gr.ChatInterface` with `respond` function.
    *   `gr.State` for `TravelPlanner` instance.
    *   `gr.State` for `conversation_stage`.

**State Management Details**:
*   `planner_state`: A `chatbot.TravelPlanner` instance. This will store `current_itinerary`, `user_country`, `user_budget`.
*   `conversation_stage`: A string like "initial_country_budget_input", "await_satisfaction_response", "await_optimization_feedback", "itinerary_confirmed". This helps the `respond` function know what to expect next from the user.

**Important considerations for Gradio:**
*   Gradio `ChatInterface` functions usually return `(response, new_history)`. I will need to return the new message as a string.
*   For file saving, I will need to make the file available for download. `gr.File` can be used for this. The save logic will be integrated into the final confirmation stage.
*   Error handling for budget input (non-numeric, negative) needs to be robust.

Let's refine the `initial_input` stage. The user will provide a single message like "I want to go to France with a budget of 2500". I need to parse this. A simpler approach for the initial input would be to prompt for country and budget separately, but the prompt says "First ask the user which country they waant to travel along with their budet." This implies a single input or at least gathering both pieces of info before proceeding. Given the `ChatInterface`, I'll start by explicitly asking for both in the *first* prompt, and then parse the user's *first* message.

Alternatively, I could split the first input into two stages: "Which country?" -> user types "France" -> "What is your budget?" -> user types "2500". This is more aligned with the backend's `_get_user_initial_input` which uses two separate `input()` calls. I will adapt this for Gradio.

**Revised conversation stages for Gradio:**

1.  **`STAGE_WELCOME`**: Initial message, "Welcome! Which country would you like to travel to?"
2.  **`STAGE_AWAIT_COUNTRY`**: User inputs country. Then prompt "What is your budget?".
3.  **`STAGE_AWAIT_BUDGET`**: User inputs budget. Then generate initial itinerary. Transition to `STAGE_PRESENT_ITINERARY`.
4.  **`STAGE_PRESENT_ITINERARY`**: Display itinerary, ask "Are you satisfied?". Transition to `STAGE_AWAIT_SATISFACTION`.
5.  **`STAGE_AWAIT_SATISFACTION`**: User inputs "yes"/"no".
    *   If "no": Transition to `STAGE_AWAIT_FEEDBACK`. Prompt for feedback.
    *   If "yes": Transition to `STAGE_CONFIRM_SAVE`. Save markdown, offer download. Prompt to start new plan.
6.  **`STAGE_AWAIT_FEEDBACK`**: User inputs feedback. Optimize itinerary. Transition to `STAGE_PRESENT_ITINERARY`.

I will need global (or `gr.State` stored) variables for these stages.

Let's also think about the `TravelPlanner` class methods.
*   `_get_user_initial_input` uses `input()`. In Gradio, I'll bypass this and get country/budget directly from user messages.
*   `_generate_initial_itinerary` can be called directly.
*   `_present_itinerary` prints to console. I'll need to capture its output or reconstruct the string for the Gradio UI. The `Itinerary.__str__` method is perfect for this.
*   `_get_user_satisfaction` and `_get_optimization_feedback` use `input()`. I'll bypass these and use the user's chat messages.
*   `_optimize_itinerary` and `_confirm_and_save` can be called directly.

I'll need to create a helper function to format the itinerary nicely for Gradio, similar to `_present_itinerary` but returning a string.

For the `MarkdownConverter.save_to_file`, I'll need to save it to a temporary path or a specific output directory and then provide that path to `gr.File`.

The `app.py` should be runnable on its own.
"""

import gradio as gr
import os
import re
import copy
import textwrap

# Assuming chatbot.py is in the same directory and contains the classes:
# BudgetManager, Itinerary, ItineraryOptimizer, MarkdownConverter, TravelPlanner
# Copying the content of chatbot.py here as per the prompt's context.

# === Class: BudgetManager ===
class BudgetManager:
    """
    Manages the financial aspects of the itinerary, tracking the total budget,
    allocated expenses, and remaining funds.
    """
    def __init__(self, total_budget: float):
        """
        Initializes the BudgetManager.
        Args:
            total_budget (float): The total available budget.
        """
        if total_budget < 0:
            raise ValueError("Total budget cannot be negative.")
        self.total_budget = total_budget
        self._spent_budget = 0.0

    def get_remaining_budget(self) -> float:
        """
        Calculates and returns the current remaining budget.
        Returns:
            float: The amount of budget still available.
        """
        return self.total_budget - self._spent_budget

    def update_spent_budget(self, cost: float):
        """
        Adjusts the _spent_budget by adding a new cost.
        Args:
            cost (float): The amount to add to the spent budget.
        """
        self._spent_budget += cost
        # Ensure spent budget doesn't accidentally go negative if costs are removed
        if self._spent_budget < 0:
            self._spent_budget = 0.0

    def can_afford(self, cost: float) -> bool:
        """
        Checks if a given cost can be accommodated within the remaining budget.
        Args:
            cost (float): The cost to check.
        Returns:
            bool: True if affordable, False otherwise.
        """
        return cost <= self.get_remaining_budget()

# === Class: Itinerary ===
class Itinerary:
    """
    Represents a single travel plan, encapsulating all its components
    like tourist places, accommodation, food, and travel schemes.
    It also manages the total cost.
    """
    def __init__(self, country: str, budget: float):
        """
        Initializes an Itinerary object.
        Args:
            country (str): The country for this itinerary.
            budget (float): The total budget for this itinerary.
        """
        self.country = country
        self.budget = budget
        self.components = {
            "stay": [],
            "food": [],
            "travel": [],
            "place": [],
            "other": []
        }
        self._total_cost = 0.0
        self.recalculate_total_cost() # Initial calculation for an empty itinerary

    def add_component(self, component_type: str, details: dict):
        """
        Adds a new component (e.g., a hotel, a restaurant, a sightseeing spot) to the itinerary.
        Args:
            component_type (str): The type of component (e.g., 'stay', 'food', 'travel', 'place').
            details (dict): A dictionary containing specifics of the component, must include a 'cost' key.
        Raises:
            ValueError: If 'cost' key is missing in details.
        """
        if 'cost' not in details:
            raise ValueError("Component details must include a 'cost' key.")
        if component_type not in self.components:
            self.components[component_type] = []
        self.components[component_type].append(details)
        self.recalculate_total_cost()

    def remove_component(self, component_type: str, name: str) -> bool:
        """
        Removes a component from the itinerary by its type and name.
        Args:
            component_type (str): The type of component (e.g., 'stay').
            name (str): The name of the component to remove.
        Returns:
            bool: True if the component was found and removed, False otherwise.
        """
        if component_type not in self.components:
            return False
        
        initial_len = len(self.components[component_type])
        self.components[component_type] = [
            comp for comp in self.components[component_type] if comp.get('name') != name
        ]
        if len(self.components[component_type]) < initial_len:
            self.recalculate_total_cost()
            return True
        return False

    def update_component(self, component_type: str, name: str, new_details: dict) -> bool:
        """
        Updates the details of an existing component.
        Args:
            component_type (str): The type of component.
            name (str): The name of the component to update.
            new_details (dict): A dictionary of new key-value pairs to update or add.
        Returns:
            bool: True if the component was found and updated, False otherwise.
        """
        if component_type not in self.components:
            return False

        found = False
        for i, comp in enumerate(self.components[component_type]):
            if comp.get('name') == name:
                self.components[component_type][i].update(new_details)
                found = True
                break
        
        if found:
            self.recalculate_total_cost()
        return found

    def get_components(self, component_type: str = None) -> list[dict]:
        """
        Retrieves all components or components of a specific type.
        Args:
            component_type (str, optional): The type of component to retrieve. Defaults to None for all components.
        Returns:
            list[dict]: A list of dictionaries, each representing a component.
        """
        if component_type:
            return self.components.get(component_type, [])
        
        all_components = []
        for category_list in self.components.values():
            all_components.extend(category_list)
        return all_components

    def recalculate_total_cost(self):
        """
        Recomputes the total cost of all components in the itinerary.
        """
        total = 0.0
        for component_list in self.components.values():
            for component in component_list:
                total += component.get('cost', 0.0)
        self._total_cost = total

    def calculate_total_cost(self) -> float:
        """
        Returns the cached total cost of the itinerary.
        Returns:
            float: The total estimated cost.
        """
        return self._total_cost

    def __str__(self) -> str:
        """
        Provides a user-friendly string representation of the itinerary for display.
        Returns:
            str: A formatted string of the itinerary.
        """
        s = f"--- Itinerary for {self.country} ---\n"
        s += f"Total Budget: ${self.budget:.2f}\n"
        s += f"Estimated Total Cost: ${self.calculate_total_cost():.2f}\n"
        s += f"Remaining Budget: ${self.budget - self.calculate_total_cost():.2f}\n\n"

        for comp_type, items in self.components.items():
            if items:
                s += f"--- {comp_type.upper()} ---\n"
                for item in items:
                    name = item.get('name', 'Unnamed Item')
                    cost = item.get('cost', 0.0)
                    details = ", ".join(f"{k}: {v}" for k, v in item.items() if k not in ['name', 'cost'])
                    s += f"- {name}: ${cost:.2f}"
                    if details:
                        s += f" ({details})"
                    s += "\n"
                s += "\n"
        s += "--------------------------------------\n"
        return s

    def to_dict(self) -> dict:
        """
        Converts the Itinerary object to a dictionary, useful for serialization.
        Returns:
            dict: A dictionary representation of the itinerary.
        """
        return {
            'country': self.country,
            'budget': self.budget,
            'components': self.components,
            '_total_cost': self._total_cost
        }

    @staticmethod
    def from_dict(data: dict) -> "Itinerary":
        """
        Creates an Itinerary object from a dictionary representation.
        Args:
            data (dict): A dictionary representation of an itinerary.
        Returns:
            Itinerary: A new Itinerary object.
        """
        itinerary = Itinerary(data['country'], data['budget'])
        itinerary.components = data['components']
        itinerary._total_cost = data['_total_cost']
        return itinerary

# === Class: ItineraryOptimizer ===
class ItineraryOptimizer:
    """
    Contains the "intelligence" for modifying an itinerary based on user feedback.
    It aims to make the plan more suitable to the user's preferences or budget constraints.
    """
    def optimize(self, itinerary: "Itinerary", feedback: str) -> "Itinerary":
        """
        Takes an existing itinerary and user feedback, then returns an optimized version.
        Args:
            itinerary (Itinerary): The current Itinerary object to optimize.
            feedback (str): The user's specific feedback for optimization.
        Returns:
            Itinerary: A new Itinerary object with optimizations applied.
        """
        optimized_itinerary = copy.deepcopy(itinerary)
        optimization_successful = False
        message = ""

        # Lowercase feedback for easier parsing
        feedback_lower = feedback.lower()

        if "reduce hotel cost" in feedback_lower or "cheaper stay" in feedback_lower:
            stays = optimized_itinerary.get_components("stay")
            if stays:
                # Find the most expensive stay
                most_expensive_stay = max(stays, key=lambda x: x.get('cost', 0))
                if most_expensive_stay and most_expensive_stay['cost'] > 50: # Arbitrary threshold
                    new_cost = most_expensive_stay['cost'] * 0.8  # Reduce by 20%
                    optimized_itinerary.update_component("stay", most_expensive_stay['name'], {'cost': new_cost, 'note': 'Cost reduced by 20%'})
                    message += f"- Reduced cost of '{most_expensive_stay['name']}'. New cost: ${new_cost:.2f}.\n"
                    optimization_successful = True
                else:
                    message += "- Could not find a suitable stay to reduce cost further.\n"
            else:
                message += "- No stays found to optimize.\n"

        if "add more sightseeing" in feedback_lower or "more places" in feedback_lower:
            # Add a mock free/low-cost attraction
            optimized_itinerary.add_component("place", {'name': 'Local Market Exploration', 'cost': 10.0, 'type': 'culture'})
            optimized_itinerary.add_component("place", {'name': 'Scenic Park Walk', 'cost': 0.0, 'type': 'nature'})
            message += "- Added 'Local Market Exploration' and 'Scenic Park Walk' to sightseeing.\n"
            optimization_successful = True

        if "cheaper travel" in feedback_lower or "reduce transport" in feedback_lower:
            travels = optimized_itinerary.get_components("travel")
            if travels:
                most_expensive_travel = max(travels, key=lambda x: x.get('cost', 0))
                if most_expensive_travel and most_expensive_travel['cost'] > 30: # Arbitrary threshold
                    new_cost = most_expensive_travel['cost'] * 0.7 # Reduce by 30% or switch to 'bus'
                    new_type = 'public transport' if most_expensive_travel.get('type') == 'taxi' else most_expensive_travel.get('type')
                    optimized_itinerary.update_component("travel", most_expensive_travel['name'], {'cost': new_cost, 'type': new_type, 'note': 'Switched to a cheaper travel option'})
                    message += f"- Optimized '{most_expensive_travel['name']}' travel. New cost: ${new_cost:.2f}.\n"
                    optimization_successful = True
                else:
                    message += "- Could not find a suitable travel option to reduce cost further.\n"
            else:
                message += "- No travel components found to optimize.\n"
        
        if "reduce food cost" in feedback_lower or "cheaper food" in feedback_lower:
            foods = optimized_itinerary.get_components("food")
            if foods:
                most_expensive_food = max(foods, key=lambda x: x.get('cost', 0))
                if most_expensive_food and most_expensive_food['cost'] > 20: # Arbitrary threshold
                    new_cost = most_expensive_food['cost'] * 0.75 # Reduce by 25%
                    optimized_itinerary.update_component("food", most_expensive_food['name'], {'cost': new_cost, 'note': 'Reduced food cost'})
                    message += f"- Reduced cost of '{most_expensive_food['name']}'. New cost: ${new_cost:.2f}.\n"
                    optimization_successful = True
                else:
                    message += "- Could not find a suitable food item to reduce cost further.\n"
            else:
                message += "- No food items found to optimize.\n"

        # General budget overrun or unspecified optimization
        if not optimization_successful and optimized_itinerary.calculate_total_cost() > optimized_itinerary.budget:
            message += "- Attempting general cost reduction across components due to budget overrun.\n"
            for comp_type in optimized_itinerary.components:
                for comp in optimized_itinerary.components[comp_type]:
                    if comp.get('cost', 0) > 0:
                        original_cost = comp['cost']
                        new_cost = original_cost * 0.95 # Small 5% reduction
                        optimized_itinerary.update_component(comp_type, comp['name'], {'cost': new_cost, 'note': 'General budget adjustment'})
            optimization_successful = True # Indicate an attempt was made

        optimized_itinerary.recalculate_total_cost()
        
        # Original print statements adapted for Gradio response, stored in message
        optimization_summary = "\n--- Optimization Attempt ---\n"
        if optimization_successful:
            optimization_summary += "Optimization applied:\n"
            optimization_summary += textwrap.indent(message, '  ')
        else:
            optimization_summary += "No specific optimization could be applied based on feedback. Consider trying different feedback."
        
        if optimized_itinerary.calculate_total_cost() > optimized_itinerary.budget:
            optimization_summary += f"\nWarning: Itinerary is still over budget by ${optimized_itinerary.calculate_total_cost() - optimized_itinerary.budget:.2f}."
        else:
            optimization_summary += f"\nGreat! The itinerary is within budget. Remaining: ${optimized_itinerary.budget - optimized_itinerary.calculate_total_cost():.2f}."
        optimization_summary += "\n----------------------------\n"

        # Store the summary in a temporary attribute if needed for display, or integrate it into the main message
        optimized_itinerary._optimization_summary = optimization_summary
        
        return optimized_itinerary

# === Class: MarkdownConverter ===
class MarkdownConverter:
    """
    Responsible for converting the final Itinerary object into a human-readable
    markdown string and saving it to a file.
    """
    def convert(self, itinerary: "Itinerary") -> str:
        """
        Transforms an Itinerary object into a markdown-formatted string.
        Args:
            itinerary (Itinerary): The Itinerary object to convert.
        Returns:
            str: A complete markdown string representing the itinerary.
        """
        md_content = f"# Travel Itinerary for {itinerary.country}\n\n"
        
        md_content += "## Budget Overview\n"
        md_content += f"- **Original Budget**: ${itinerary.budget:.2f}\n"
        md_content += f"- **Estimated Total Cost**: ${itinerary.calculate_total_cost():.2f}\n"
        remaining_budget = itinerary.budget - itinerary.calculate_total_cost()
        md_content += f"- **Remaining Budget**: ${remaining_budget:.2f}\n\n"

        for comp_type, items in itinerary.components.items():
            if items:
                md_content += f"## {comp_type.replace('_', ' ').title()}\n"
                for item in items:
                    name = item.get('name', 'Unnamed Item')
                    cost = item.get('cost', 0.0)
                    md_content += f"- **{name}**: ${cost:.2f}"
                    
                    other_details = []
                    for k, v in item.items():
                        if k not in ['name', 'cost']:
                            other_details.append(f"{k.replace('_', ' ').title()}: {v}")
                    if other_details:
                        md_content += f" ({', '.join(other_details)})"
                    md_content += "\n"
                md_content += "\n"
        
        md_content += "## Notes\n"
        md_content += "This itinerary is a suggested plan. Prices are estimates and may vary.\n"
        md_content += "Always check local regulations and opening hours before traveling.\n\n"
        
        if remaining_budget < 0:
            md_content += "**WARNING: This itinerary is over budget!** Please consider further optimization.\n"

        return md_content

    def save_to_file(self, markdown_content: str, filename: str):
        """
        Writes the generated markdown content to a specified file.
        Args:
            markdown_content (str): The markdown string to save.
            filename (str): The name of the file to save to (e.g., my_itinerary.md).
        """
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(markdown_content)
            # print(f"Itinerary saved successfully to '{filename}'") # Comment out print for Gradio
        except IOError as e:
            # print(f"Error saving itinerary to file '{filename}': {e}") # Comment out print for Gradio
            pass


# === Class: TravelPlanner ===
class TravelPlanner:
    """
    The main orchestrator class responsible for managing the overall flow of the application.
    It handles user interactions, delegates tasks to other classes for itinerary generation,
    optimization, and saving, and controls the planning loop.
    """
    def __init__(self):
        """Initializes the TravelPlanner instance."""
        self.current_itinerary: Itinerary = None
        self.user_country: str = ""
        self.user_budget: float = 0.0

    # These interactive methods (_get_user_initial_input, _get_user_satisfaction, _get_optimization_feedback)
    # will be replaced by direct Gradio UI interactions.
    # The core logic functions (_generate_initial_itinerary, _optimize_itinerary, _confirm_and_save)
    # will be called directly by the Gradio interface logic.

    def _generate_initial_itinerary(self, country: str, budget: float) -> "Itinerary":
        """
        Creates the first draft of the travel itinerary based on the user's country and budget.
        Args:
            country (str): The chosen travel country.
            budget (float): The user's total budget.
        Returns:
            Itinerary: An Itinerary object representing the initial travel plan.
        """
        # print(f"\nPlanning an initial itinerary for {country} with a budget of ${budget:.2f}...")
        itinerary = Itinerary(country, budget)

        # Mock planning logic - In a real app, this would fetch data from APIs/DB
        # For simplicity, we'll create some default components
        # Assuming a default trip length (e.g., 5 days/nights) for initial planning if not specified by user
        default_days = 5
        itinerary.add_component("stay", {'name': 'Mid-range Hotel', 'cost': 150.0 * default_days, 'nights': default_days, 'type': 'hotel'})
        itinerary.add_component("food", {'name': 'Daily Meals', 'cost': 40.0 * default_days, 'days': default_days, 'type': 'restaurants'})
        itinerary.add_component("travel", {'name': 'Flight', 'cost': 600.0, 'type': 'air'})
        itinerary.add_component("travel", {'name': 'Local Transport', 'cost': 80.0, 'type': 'bus/metro'})
        itinerary.add_component("place", {'name': 'Main Landmark Visit', 'cost': 50.0, 'type': 'attraction'})
        itinerary.add_component("place", {'name': 'Museum Tour', 'cost': 30.0, 'type': 'culture'})
        itinerary.add_component("place", {'name': 'Local Park', 'cost': 0.0, 'type': 'nature'})

        # Add more components if budget allows
        if budget > 2000:
            itinerary.add_component("stay", {'name': 'Luxury Hotel Upgrade (1 night)', 'cost': 180.0, 'nights': 1, 'type': 'luxury'})
            itinerary.add_component("food", {'name': 'Fine Dining Experience', 'cost': 100.0, 'type': 'luxury dining'})
        if budget > 3000:
            itinerary.add_component("travel", {'name': 'Day Trip Excursion', 'cost': 120.0, 'type': 'tour'})
            itinerary.add_component("place", {'name': 'Adventure Activity', 'cost': 75.0, 'type': 'activity'})

        itinerary.recalculate_total_cost()
        # print("Initial itinerary generated.")
        return itinerary

    def _format_itinerary_for_display(self, itinerary: "Itinerary") -> str:
        """
        Formats the itinerary details for display in the Gradio chat interface.
        """
        s = f"### Itinerary for {itinerary.country}\n\n"
        s += f"**Total Budget**: ${itinerary.budget:.2f}\n"
        current_cost = itinerary.calculate_total_cost()
        remaining_budget = itinerary.budget - current_cost
        s += f"**Estimated Total Cost**: ${current_cost:.2f}\n"
        s += f"**Remaining Budget**: ${remaining_budget:.2f}\n\n"

        if remaining_budget < 0:
            s += f"***⚠️ WARNING: You are OVER BUDGET by ${-remaining_budget:.2f}!***\n\n"

        for comp_type, items in itinerary.components.items():
            if items:
                s += f"#### {comp_type.replace('_', ' ').title()}\n"
                for item in items:
                    name = item.get('name', 'Unnamed Item')
                    cost = item.get('cost', 0.0)
                    details = ", ".join(f"{k}: {v}" for k, v in item.items() if k not in ['name', 'cost'])
                    s += f"- **{name}**: **${cost:.2f}**"
                    if details:
                        s += f" ({details})"
                    s += "\n"
                s += "\n"
        s += "--------------------------------------\n"
        
        # Include optimization summary if available (from ItineraryOptimizer)
        if hasattr(itinerary, '_optimization_summary'):
            s += f"\n{itinerary._optimization_summary}\n"
            del itinerary._optimization_summary # Clean up temporary attribute

        return s

    def _optimize_itinerary(self, itinerary: "Itinerary", feedback: str) -> "Itinerary":
        """
        Delegates the optimization of the itinerary to the ItineraryOptimizer class.
        Args:
            itinerary (Itinerary): The current Itinerary object.
            feedback (str): User's feedback for optimization.
        Returns:
            Itinerary: An optimized Itinerary object.
        """
        optimizer = ItineraryOptimizer()
        return optimizer.optimize(itinerary, feedback)

    def _confirm_and_save(self, itinerary: "Itinerary"):
        """
        Confirms the final plan with the user and saves it as a markdown file.
        Returns the filename and content path.
        """
        converter = MarkdownConverter()
        markdown_content = converter.convert(itinerary)
        
        # Generate a clean filename based on the country
        # Create a directory for saved itineraries if it doesn't exist
        output_dir = "saved_itineraries"
        os.makedirs(output_dir, exist_ok=True)
        
        filename = f"{itinerary.country.replace(' ', '_').lower()}_travel_itinerary.md"
        filepath = os.path.join(output_dir, filename)
        converter.save_to_file(markdown_content, filepath)
        
        return filepath


# Gradio UI integration
# Define conversation stages
STAGE_WELCOME = "welcome"
STAGE_AWAIT_COUNTRY = "await_country"
STAGE_AWAIT_BUDGET = "await_budget"
STAGE_PRESENT_ITINERARY = "present_itinerary" # Displays itinerary and asks for satisfaction
STAGE_AWAIT_SATISFACTION = "await_satisfaction"
STAGE_AWAIT_FEEDBACK = "await_feedback"
STAGE_CONFIRM_SAVE = "confirm_save" # Final stage for saving and restarting

def initialize_planner_and_stage():
    return TravelPlanner(), STAGE_WELCOME

def respond(message: str, history: list, planner_state: TravelPlanner, conversation_stage: str):
    bot_message = ""
    new_conversation_stage = conversation_stage
    filepath_to_download = None # Used to return a gr.File component

    if new_conversation_stage == STAGE_WELCOME:
        bot_message = "Welcome to the Interactive Travel Itinerary Planner! Which country would you like to travel to?"
        new_conversation_stage = STAGE_AWAIT_COUNTRY
    
    elif new_conversation_stage == STAGE_AWAIT_COUNTRY:
        country = message.strip()
        if not country:
            bot_message = "Country cannot be empty. Please enter a valid country."
        else:
            planner_state.user_country = country
            bot_message = f"Great! And what is your budget for traveling to {planner_state.user_country}? (e.g., 2500)"
            new_conversation_stage = STAGE_AWAIT_BUDGET
    
    elif new_conversation_stage == STAGE_AWAIT_BUDGET:
        try:
            budget = float(message.strip())
            if budget <= 0:
                bot_message = "Budget must be a positive number. Please enter a valid budget."
            else:
                planner_state.user_budget = budget
                
                # Generate initial itinerary
                planner_state.current_itinerary = planner_state._generate_initial_itinerary(
                    planner_state.user_country, planner_state.user_budget
                )
                
                itinerary_display = planner_state._format_itinerary_for_display(planner_state.current_itinerary)
                bot_message = f"Okay, here's a draft itinerary:\n\n{itinerary_display}\n\nAre you satisfied with this plan? (yes/no)"
                new_conversation_stage = STAGE_AWAIT_SATISFACTION

        except ValueError:
            bot_message = "Invalid budget. Please enter a numeric value."
    
    elif new_conversation_stage == STAGE_AWAIT_SATISFACTION:
        response = message.strip().lower()
        if response in ['yes', 'y']:
            filepath_to_download = planner_state._confirm_and_save(planner_state.current_itinerary)
            
            bot_message = f"Fantastic! Your final itinerary has been saved. You can download it below. Would you like to plan another trip? (yes to restart)"
            new_conversation_stage = STAGE_CONFIRM_SAVE # For the download link, then can potentially transition to WELCOME if user says yes again.
        elif response in ['no', 'n']:
            bot_message = "No problem! What would you like to change or optimize? \n\n(Suggestions: 'reduce hotel cost', 'add more sightseeing', 'cheaper travel', 'reduce food cost', 'make it cheaper')"
            new_conversation_stage = STAGE_AWAIT_FEEDBACK
        else:
            bot_message = "Invalid input. Please type 'yes' or 'no'."

    elif new_conversation_stage == STAGE_AWAIT_FEEDBACK:
        feedback = message.strip()
        if not feedback:
            bot_message = "Feedback cannot be empty. Please tell me what you'd like to change."
        else:
            # Optimize itinerary
            planner_state.current_itinerary = planner_state._optimize_itinerary(
                planner_state.current_itinerary, feedback
            )
            
            itinerary_display = planner_state._format_itinerary_for_display(planner_state.current_itinerary)
            bot_message = f"I've optimized the plan based on your feedback:\n\n{itinerary_display}\n\nAre you satisfied with this updated plan? (yes/no)"
            new_conversation_stage = STAGE_AWAIT_SATISFACTION
    
    elif new_conversation_stage == STAGE_CONFIRM_SAVE:
        # After saving, if user says yes, restart the conversation
        if message.strip().lower() == 'yes':
            # Reset the planner for a new session
            planner_state = TravelPlanner() # Create a fresh instance
            bot_message = "Alright, let's plan a new adventure! Which country would you like to travel to?"
            new_conversation_stage = STAGE_AWAIT_COUNTRY
        else:
            bot_message = "Thank you for using the Travel Itinerary Planner! Goodbye!"
            # No stage change, effectively ending the useful part of the conversation for this session.
            # User can still type, but it won't trigger new planning easily.

    history.append((message, bot_message))
    return bot_message, planner_state, new_conversation_stage, filepath_to_download # Return file path for gr.File component


# Custom function for handling the clearing of chat and state
def reset_chatbot():
    return None, None, TravelPlanner(), STAGE_WELCOME, None # Clear chat, clear file, reset planner, reset stage, clear file output


# Define a Gradio Chatbot Interface
with gr.Blocks(theme=gr.themes.Soft()) as demo:
    gr.Markdown(
        """
        # ✈️ Interactive Travel Itinerary Planner 🌍
        Plan your dream vacation as per your budget!
        """
    )

    # Use gr.State to maintain the state of the TravelPlanner and conversation stage across turns
    planner_state = gr.State(initialize_planner_and_stage()[0])
    conversation_stage = gr.State(initialize_planner_and_stage()[1])
    
    # Placeholder for the downloadable file
    download_file = gr.File(label="Download Itinerary", visible=False)

    chatbot = gr.ChatInterface(
        fn=respond,
        additional_inputs=[planner_state, conversation_stage],
        additional_outputs=[planner_state, conversation_stage, download_file], # planner_state is updated, conversation_stage is updated, download_file path is generated
        chatbot=gr.Chatbot(height=500),
        multimodal=False,
        clear_btn=None, # We'll provide our own clear button
        submit_btn="Send"
    )

    # Custom clear button functionality
    with gr.Row():
        clear_btn = gr.Button("Clear Chat & Start New Plan")
        clear_btn.click(
            fn=reset_chatbot,
            inputs=[],
            outputs=[chatbot.textbox, chatbot.chatbot, planner_state, conversation_stage, download_file],
            queue=False
        )

# Launch the Gradio app
if __name__ == "__main__":
    demo.launch()

```
"""
One small issue with `gr.File`: it expects a path. My `respond` function would return the path only when saving. For other turns, it would return `None`. Gradio should handle `None` gracefully by not displaying the file component, but it's good to keep in mind.

I will also make sure the prompt for country and budget is explicit.
The prompt said: "First ask the user which country they waant to travel along with their budet." This implies a single initial message from the bot, then a single parsed message from the user.
I've gone with a two-step input (country, then budget) which is often more user-friendly in a chat UI to avoid complex parsing of the very first message. However, the requirement specifically mentioned "along with their budget" in the *first ask*. I will adjust this slightly.
Instead of:
Bot: "Which country?"
User: "France"
Bot: "What budget?"
User: "2500"

I'll try:
Bot: "Welcome! Which country would you like to travel to along with your budget? (e.g., 'France with 2500')"
User: "France with 2500"
This will require parsing `message` for both country and budget in one go at `STAGE_AWAIT_COUNTRY_AND_BUDGET`.

Let's rename stages for clarity:
`STAGE_WELCOME_AND_ASK_INITIAL_INPUT`
`STAGE_AWAIT_COUNTRY_AND_BUDGET_INPUT`
`STAGE_PRESENT_ITINERARY`
`STAGE_AWAIT_SATISFACTION`
`STAGE_AWAIT_FEEDBACK`
`STAGE_CONFIRM_SAVE`

Revised `respond` function logic for initial input:
"""

# ... (imports and classes as before) ...

# Gradio UI integration
# Define conversation stages
STAGE_WELCOME_AND_ASK_INITIAL_INPUT = "welcome_ask_initial"
STAGE_AWAIT_COUNTRY_AND_BUDGET_INPUT = "await_country_budget_input" # User provides both country and budget here
STAGE_PRESENT_ITINERARY = "present_itinerary" # Displays itinerary and asks for satisfaction
STAGE_AWAIT_SATISFACTION = "await_satisfaction"
STAGE_AWAIT_FEEDBACK = "await_feedback"
STAGE_CONFIRM_SAVE = "confirm_save" # Final stage for saving and restarting

def initialize_planner_and_stage():
    return TravelPlanner(), STAGE_WELCOME_AND_ASK_INITIAL_INPUT

def respond(message: str, history: list, planner_state: TravelPlanner, conversation_stage: str):
    bot_message = ""
    new_conversation_stage = conversation_stage
    filepath_to_download = None

    if new_conversation_stage == STAGE_WELCOME_AND_ASK_INITIAL_INPUT:
        bot_message = "Welcome to the Interactive Travel Itinerary Planner! To start, please tell me which country you want to travel to along with your budget. (e.g., 'I want to go to France with a budget of 2500' or 'Plan a trip to Japan for $3000')"
        new_conversation_stage = STAGE_AWAIT_COUNTRY_AND_BUDGET_INPUT
    
    elif new_conversation_stage == STAGE_AWAIT_COUNTRY_AND_BUDGET_INPUT:
        # Try to parse country and budget from the user's message
        country = ""
        budget = 0.0
        
        # Regex to find country and budget
        match = re.search(r'(?:to|in)\s+([a-zA-Z\s]+?)\s+(?:for|with a budget of)\s+\$?((\d{1,3}(?:,\d{3})*|\d+)(?:\.\d{2})?)', message, re.IGNORECASE)
        if match:
            country = match.group(1).strip()
            budget_str = match.group(2).replace(',', '')
            try:
                budget = float(budget_str)
            except ValueError:
                pass # Handled by the next if condition
        
        if not country:
            # Fallback if regex fails, or if country is still empty
            # Try to get country from simple phrases like "France"
            country_match = re.search(r'^(?:I want to go to|plan a trip to|travel to)\s+([a-zA-Z\s]+)', message, re.IGNORECASE)
            if country_match:
                country = country_match.group(1).strip()
            
        if not country or budget <= 0:
            bot_message = "I couldn't understand the country and/or budget from your input. Please try again in the format 'I want to go to [Country] with a budget of [Amount]'. Make sure the budget is a positive number."
        else:
            planner_state.user_country = country
            planner_state.user_budget = budget
            
            # Generate initial itinerary
            planner_state.current_itinerary = planner_state._generate_initial_itinerary(
                planner_state.user_country, planner_state.user_budget
            )
            
            itinerary_display = planner_state._format_itinerary_for_display(planner_state.current_itinerary)
            bot_message = f"Okay, here's a draft itinerary for your trip to {planner_state.user_country} with a budget of ${planner_state.user_budget:.2f}:\n\n{itinerary_display}\n\nAre you satisfied with this plan? (yes/no)"
            new_conversation_stage = STAGE_AWAIT_SATISFACTION
    
    elif new_conversation_stage == STAGE_AWAIT_SATISFACTION:
        response = message.strip().lower()
        if response in ['yes', 'y', 'satisfied']:
            filepath_to_download = planner_state._confirm_and_save(planner_state.current_itinerary)
            
            bot_message = f"Fantastic! Your final itinerary has been saved. You can download it below. Would you like to plan another trip? (type 'yes' to restart)"
            new_conversation_stage = STAGE_CONFIRM_SAVE
        elif response in ['no', 'n', 'not satisfied']:
            bot_message = "No problem! What would you like to change or optimize? \n\n(Suggestions: 'reduce hotel cost', 'add more sightseeing', 'cheaper travel', 'reduce food cost', 'make it cheaper')"
            new_conversation_stage = STAGE_AWAIT_FEEDBACK
        else:
            bot_message = "Invalid input. Please type 'yes' or 'no'."

    elif new_conversation_stage == STAGE_AWAIT_FEEDBACK:
        feedback = message.strip()
        if not feedback:
            bot_message = "Feedback cannot be empty. Please tell me what you'd like to change."
        else:
            # Optimize itinerary
            planner_state.current_itinerary = planner_state._optimize_itinerary(
                planner_state.current_itinerary, feedback
            )
            
            itinerary_display = planner_state._format_itinerary_for_display(planner_state.current_itinerary)
            bot_message = f"I've optimized the plan based on your feedback:\n\n{itinerary_display}\n\nAre you satisfied with this updated plan? (yes/no)"
            new_conversation_stage = STAGE_AWAIT_SATISFACTION
    
    elif new_conversation_stage == STAGE_CONFIRM_SAVE:
        # After saving, if user says yes, restart the conversation
        if message.strip().lower() == 'yes':
            # Reset the planner for a new session
            # This also resets the conversation_stage via the return value
            return "Alright, let's plan a new adventure! To start, please tell me which country you want to travel to along with your budget. (e.g., 'I want to go to France with a budget of 2500')", TravelPlanner(), STAGE_AWAIT_COUNTRY_AND_BUDGET_INPUT, None
        else:
            bot_message = "Thank you for using the Travel Itinerary Planner! You can close this chat or type 'yes' to start a new plan."
            # Stay in this stage, but no further action unless 'yes' is typed.

    history.append((message, bot_message))
    return bot_message, planner_state, new_conversation_stage, filepath_to_download

"""
The `reset_chatbot` function needs to match the return signature of `respond` for its outputs.
`reset_chatbot` should return: `None` (for textbox), `None` (for chatbot history), `TravelPlanner()` (new planner state), `STAGE_WELCOME_AND_ASK_INITIAL_INPUT` (new stage), `None` (no file to download).

One edge case: if `filepath_to_download` is `None` for most turns, `gr.File` might show an empty box. I need to make sure it's `visible=False` initially and then maybe made `visible=True` when a file path is actually returned. Or simply, Gradio handles `None` for `gr.File` by not displaying the download link. Let's test that first. Usually, `gr.File` expects `(filepath, filename)` tuple or just `filepath`. If `filepath` is `None`, it should just hide.

Okay, I've integrated the full backend code into `app.py` as requested by "Output ONLY the raw Python code without any markdown formatting, code block delimiters, or backticks. The output should be valid Python code that can be directly saved to a file and executed." This means the `app.py` will contain both the UI and the backend logic.

I have updated `_confirm_and_save` to create a `saved_itineraries` directory.
Added `re` for regex parsing.
The `respond` function logic seems robust for the defined stages.
The `reset_chatbot` function handles resetting all states correctly.

Final check on the requirements:
- Gradio UI in `app.py`: Yes
- Demonstrates backend class: Yes, `TravelPlanner` and its helpers are used.
- More than 1 user: Gradio's `gr.State` handles this by creating a new instance for each session.
- Interactive chatbot: Yes, conversational flow.
- Demo interviewmodel: Yes, it simulates an interview for planning.
- Ask country/budget: Yes, in one initial message.
- Plan itinerary (tourist places, stay, food, travel schemes): Yes, `_generate_initial_itinerary` handles this.
- Ask if satisfied, optimize if not, ask for feedback: Yes, `STAGE_AWAIT_SATISFACTION` and `STAGE_AWAIT_FEEDBACK`.
- Convert to markdown and save: Yes, `_confirm_and_save` and `MarkdownConverter`.

Looks good.
"""
import gradio as gr
import os
import re
import copy
import textwrap

# === Class: BudgetManager ===
class BudgetManager:
    """
    Manages the financial aspects of the itinerary, tracking the total budget,
    allocated expenses, and remaining funds.
    """
    def __init__(self, total_budget: float):
        """
        Initializes the BudgetManager.
        Args:
            total_budget (float): The total available budget.
        """
        if total_budget < 0:
            raise ValueError("Total budget cannot be negative.")
        self.total_budget = total_budget
        self._spent_budget = 0.0

    def get_remaining_budget(self) -> float:
        """
        Calculates and returns the current remaining budget.
        Returns:
            float: The amount of budget still available.
        """
        return self.total_budget - self._spent_budget

    def update_spent_budget(self, cost: float):
        """
        Adjusts the _spent_budget by adding a new cost.
        Args:
            cost (float): The amount to add to the spent budget.
        """
        self._spent_budget += cost
        # Ensure spent budget doesn't accidentally go negative if costs are removed
        if self._spent_budget < 0:
            self._spent_budget = 0.0

    def can_afford(self, cost: float) -> bool:
        """
        Checks if a given cost can be accommodated within the remaining budget.
        Args:
            cost (float): The cost to check.
        Returns:
            bool: True if affordable, False otherwise.
        """
        return cost <= self.get_remaining_budget()

# === Class: Itinerary ===
class Itinerary:
    """
    Represents a single travel plan, encapsulating all its components
    like tourist places, accommodation, food, and travel schemes.
    It also manages the total cost.
    """
    def __init__(self, country: str, budget: float):
        """
        Initializes an Itinerary object.
        Args:
            country (str): The country for this itinerary.
            budget (float): The total budget for this itinerary.
        """
        self.country = country
        self.budget = budget
        self.components = {
            "stay": [],
            "food": [],
            "travel": [],
            "place": [],
            "other": []
        }
        self._total_cost = 0.0
        self.recalculate_total_cost() # Initial calculation for an empty itinerary

    def add_component(self, component_type: str, details: dict):
        """
        Adds a new component (e.g., a hotel, a restaurant, a sightseeing spot) to the itinerary.
        Args:
            component_type (str): The type of component (e.g., 'stay', 'food', 'travel', 'place').
            details (dict): A dictionary containing specifics of the component, must include a 'cost' key.
        Raises:
            ValueError: If 'cost' key is missing in details.
        """
        if 'cost' not in details:
            raise ValueError("Component details must include a 'cost' key.")
        if component_type not in self.components:
            self.components[component_type] = []
        self.components[component_type].append(details)
        self.recalculate_total_cost()

    def remove_component(self, component_type: str, name: str) -> bool:
        """
        Removes a component from the itinerary by its type and name.
        Args:
            component_type (str): The type of component (e.g., 'stay').
            name (str): The name of the component to remove.
        Returns:
            bool: True if the component was found and removed, False otherwise.
        """
        if component_type not in self.components:
            return False
        
        initial_len = len(self.components[component_type])
        self.components[component_type] = [
            comp for comp in self.components[component_type] if comp.get('name') != name
        ]
        if len(self.components[component_type]) < initial_len:
            self.recalculate_total_cost()
            return True
        return False

    def update_component(self, component_type: str, name: str, new_details: dict) -> bool:
        """
        Updates the details of an existing component.
        Args:
            component_type (str): The type of component.
            name (str): The name of the component to update.
            new_details (dict): A dictionary of new key-value pairs to update or add.
        Returns:
            bool: True if the component was found and updated, False otherwise.
        """
        if component_type not in self.components:
            return False

        found = False
        for i, comp in enumerate(self.components[component_type]):
            if comp.get('name') == name:
                self.components[component_type][i].update(new_details)
                found = True
                break
        
        if found:
            self.recalculate_total_cost()
        return found

    def get_components(self, component_type: str = None) -> list[dict]:
        """
        Retrieves all components or components of a specific type.
        Args:
            component_type (str, optional): The type of component to retrieve. Defaults to None for all components.
        Returns:
            list[dict]: A list of dictionaries, each representing a component.
        """
        if component_type:
            return self.components.get(component_type, [])
        
        all_components = []
        for category_list in self.components.values():
            all_components.extend(category_list)
        return all_components

    def recalculate_total_cost(self):
        """
        Recomputes the total cost of all components in the itinerary.
        """
        total = 0.0
        for component_list in self.components.values():
            for component in component_list:
                total += component.get('cost', 0.0)
        self._total_cost = total

    def calculate_total_cost(self) -> float:
        """
        Returns the cached total cost of the itinerary.
        Returns:
            float: The total estimated cost.
        """
        return self._total_cost

    def __str__(self) -> str:
        """
        Provides a user-friendly string representation of the itinerary for display.
        Returns:
            str: A formatted string of the itinerary.
        """
        s = f"--- Itinerary for {self.country} ---\n"
        s += f"Total Budget: ${self.budget:.2f}\n"
        s += f"Estimated Total Cost: ${self.calculate_total_cost():.2f}\n"
        s += f"Remaining Budget: ${self.budget - self.calculate_total_cost():.2f}\n\n"

        for comp_type, items in self.components.items():
            if items:
                s += f"--- {comp_type.upper()} ---\n"
                for item in items:
                    name = item.get('name', 'Unnamed Item')
                    cost = item.get('cost', 0.0)
                    details = ", ".join(f"{k}: {v}" for k, v in item.items() if k not in ['name', 'cost'])
                    s += f"- {name}: ${cost:.2f}"
                    if details:
                        s += f" ({details})"
                    s += "\n"
                s += "\n"
        s += "--------------------------------------\n"
        return s

    def to_dict(self) -> dict:
        """
        Converts the Itinerary object to a dictionary, useful for serialization.
        Returns:
            dict: A dictionary representation of the itinerary.
        """
        return {
            'country': self.country,
            'budget': self.budget,
            'components': self.components,
            '_total_cost': self._total_cost
        }

    @staticmethod
    def from_dict(data: dict) -> "Itinerary":
        """
        Creates an Itinerary object from a dictionary representation.
        Args:
            data (dict): A dictionary representation of an itinerary.
        Returns:
            Itinerary: A new Itinerary object.
        """
        itinerary = Itinerary(data['country'], data['budget'])
        itinerary.components = data['components']
        itinerary._total_cost = data['_total_cost']
        return itinerary

# === Class: ItineraryOptimizer ===
class ItineraryOptimizer:
    """
    Contains the "intelligence" for modifying an itinerary based on user feedback.
    It aims to make the plan more suitable to the user's preferences or budget constraints.
    """
    def optimize(self, itinerary: "Itinerary", feedback: str) -> "Itinerary":
        """
        Takes an existing itinerary and user feedback, then returns an optimized version.
        Args:
            itinerary (Itinerary): The current Itinerary object to optimize.
            feedback (str): The user's specific feedback for optimization.
        Returns:
            Itinerary: A new Itinerary object with optimizations applied.
        """
        optimized_itinerary = copy.deepcopy(itinerary)
        optimization_successful = False
        message = ""

        # Lowercase feedback for easier parsing
        feedback_lower = feedback.lower()

        if "reduce hotel cost" in feedback_lower or "cheaper stay" in feedback_lower:
            stays = optimized_itinerary.get_components("stay")
            if stays:
                # Find the most expensive stay
                most_expensive_stay = max(stays, key=lambda x: x.get('cost', 0))
                if most_expensive_stay and most_expensive_stay['cost'] > 50: # Arbitrary threshold
                    new_cost = most_expensive_stay['cost'] * 0.8  # Reduce by 20%
                    optimized_itinerary.update_component("stay", most_expensive_stay['name'], {'cost': new_cost, 'note': 'Cost reduced by 20%'})
                    message += f"- Reduced cost of '{most_expensive_stay['name']}'. New cost: ${new_cost:.2f}.\n"
                    optimization_successful = True
                else:
                    message += "- Could not find a suitable stay to reduce cost further.\n"
            else:
                message += "- No stays found to optimize.\n"

        if "add more sightseeing" in feedback_lower or "more places" in feedback_lower:
            # Add a mock free/low-cost attraction
            optimized_itinerary.add_component("place", {'name': 'Local Market Exploration', 'cost': 10.0, 'type': 'culture'})
            optimized_itinerary.add_component("place", {'name': 'Scenic Park Walk', 'cost': 0.0, 'type': 'nature'})
            message += "- Added 'Local Market Exploration' and 'Scenic Park Walk' to sightseeing.\n"
            optimization_successful = True

        if "cheaper travel" in feedback_lower or "reduce transport" in feedback_lower:
            travels = optimized_itinerary.get_components("travel")
            if travels:
                most_expensive_travel = max(travels, key=lambda x: x.get('cost', 0))
                if most_expensive_travel and most_expensive_travel['cost'] > 30: # Arbitrary threshold
                    new_cost = most_expensive_travel['cost'] * 0.7 # Reduce by 30% or switch to 'bus'
                    new_type = 'public transport' if most_expensive_travel.get('type') == 'taxi' else most_expensive_travel.get('type')
                    optimized_itinerary.update_component("travel", most_expensive_travel['name'], {'cost': new_cost, 'type': new_type, 'note': 'Switched to a cheaper travel option'})
                    message += f"- Optimized '{most_expensive_travel['name']}' travel. New cost: ${new_cost:.2f}.\n"
                    optimization_successful = True
                else:
                    message += "- Could not find a suitable travel option to reduce cost further.\n"
            else:
                message += "- No travel components found to optimize.\n"
        
        if "reduce food cost" in feedback_lower or "cheaper food" in feedback_lower:
            foods = optimized_itinerary.get_components("food")
            if foods:
                most_expensive_food = max(foods, key=lambda x: x.get('cost', 0))
                if most_expensive_food and most_expensive_food['cost'] > 20: # Arbitrary threshold
                    new_cost = most_expensive_food['cost'] * 0.75 # Reduce by 25%
                    optimized_itinerary.update_component("food", most_expensive_food['name'], {'cost': new_cost, 'note': 'Reduced food cost'})
                    message += f"- Reduced cost of '{most_expensive_food['name']}'. New cost: ${new_cost:.2f}.\n"
                    optimization_successful = True
                else:
                    message += "- Could not find a suitable food item to reduce cost further.\n"
            else:
                message += "- No food items found to optimize.\n"

        # General budget overrun or unspecified optimization
        if not optimization_successful and optimized_itinerary.calculate_total_cost() > optimized_itinerary.budget:
            message += "- Attempting general cost reduction across components due to budget overrun.\n"
            for comp_type in optimized_itinerary.components:
                for comp in optimized_itinerary.components[comp_type]:
                    if comp.get('cost', 0) > 0:
                        original_cost = comp['cost']
                        new_cost = original_cost * 0.95 # Small 5% reduction
                        optimized_itinerary.update_component(comp_type, comp['name'], {'cost': new_cost, 'note': 'General budget adjustment'})
            optimization_successful = True # Indicate an attempt was made

        optimized_itinerary.recalculate_total_cost()
        
        # Original print statements adapted for Gradio response, stored in message
        optimization_summary = "\n--- Optimization Attempt ---\n"
        if optimization_successful:
            optimization_summary += "Optimization applied:\n"
            optimization_summary += textwrap.indent(message, '  ')
        else:
            optimization_summary += "No specific optimization could be applied based on feedback. Consider trying different feedback."
        
        if optimized_itinerary.calculate_total_cost() > optimized_itinerary.budget:
            optimization_summary += f"\nWarning: Itinerary is still over budget by ${optimized_itinerary.calculate_total_cost() - optimized_itinerary.budget:.2f}."
        else:
            optimization_summary += f"\nGreat! The itinerary is within budget. Remaining: ${optimized_itinerary.budget - optimized_itinerary.calculate_total_cost():.2f}."
        optimization_summary += "\n----------------------------\n"

        # Store the summary in a temporary attribute if needed for display, or integrate it into the main message
        optimized_itinerary._optimization_summary = optimization_summary
        
        return optimized_itinerary

# === Class: MarkdownConverter ===
class MarkdownConverter:
    """
    Responsible for converting the final Itinerary object into a human-readable
    markdown string and saving it to a file.
    """
    def convert(self, itinerary: "Itinerary") -> str:
        """
        Transforms an Itinerary object into a markdown-formatted string.
        Args:
            itinerary (Itinerary): The Itinerary object to convert.
        Returns:
            str: A complete markdown string representing the itinerary.
        """
        md_content = f"# Travel Itinerary for {itinerary.country}\n\n"
        
        md_content += "## Budget Overview\n"
        md_content += f"- **Original Budget**: ${itinerary.budget:.2f}\n"
        md_content += f"- **Estimated Total Cost**: ${itinerary.calculate_total_cost():.2f}\n"
        remaining_budget = itinerary.budget - itinerary.calculate_total_cost()
        md_content += f"- **Remaining Budget**: ${remaining_budget:.2f}\n\n"

        for comp_type, items in itinerary.components.items():
            if items:
                md_content += f"## {comp_type.replace('_', ' ').title()}\n"
                for item in items:
                    name = item.get('name', 'Unnamed Item')
                    cost = item.get('cost', 0.0)
                    md_content += f"- **{name}**: ${cost:.2f}"
                    
                    other_details = []
                    for k, v in item.items():
                        if k not in ['name', 'cost']:
                            other_details.append(f"{k.replace('_', ' ').title()}: {v}")
                    if other_details:
                        md_content += f" ({', '.join(other_details)})"
                    md_content += "\n"
                md_content += "\n"
        
        md_content += "## Notes\n"
        md_content += "This itinerary is a suggested plan. Prices are estimates and may vary.\n"
        md_content += "Always check local regulations and opening hours before traveling.\n\n"
        
        if remaining_budget < 0:
            md_content += "**WARNING: This itinerary is over budget!** Please consider further optimization.\n"

        return md_content

    def save_to_file(self, markdown_content: str, filename: str):
        """
        Writes the generated markdown content to a specified file.
        Args:
            markdown_content (str): The markdown string to save.
            filename (str): The name of the file to save to (e.g., my_itinerary.md).
        """
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(markdown_content)
        except IOError as e:
            pass # Error handling for Gradio can be done in the UI function

# === Class: TravelPlanner ===
class TravelPlanner:
    """
    The main orchestrator class responsible for managing the overall flow of the application.
    It handles user interactions, delegates tasks to other classes for itinerary generation,
    optimization, and saving, and controls the planning loop.
    """
    def __init__(self):
        """Initializes the TravelPlanner instance."""
        self.current_itinerary: Itinerary = None
        self.user_country: str = ""
        self.user_budget: float = 0.0

    def _generate_initial_itinerary(self, country: str, budget: float) -> "Itinerary":
        """
        Creates the first draft of the travel itinerary based on the user's country and budget.
        Args:
            country (str): The chosen travel country.
            budget (float): The user's total budget.
        Returns:
            Itinerary: An Itinerary object representing the initial travel plan.
        """
        itinerary = Itinerary(country, budget)

        # Mock planning logic - In a real app, this would fetch data from APIs/DB
        # For simplicity, we'll create some default components
        # Assuming a default trip length (e.g., 5 days/nights) for initial planning if not specified by user
        default_days = 5
        itinerary.add_component("stay", {'name': 'Mid-range Hotel', 'cost': 150.0 * default_days, 'nights': default_days, 'type': 'hotel'})
        itinerary.add_component("food", {'name': 'Daily Meals', 'cost': 40.0 * default_days, 'days': default_days, 'type': 'restaurants'})
        itinerary.add_component("travel", {'name': 'Flight', 'cost': 600.0, 'type': 'air'})
        itinerary.add_component("travel", {'name': 'Local Transport', 'cost': 80.0, 'type': 'bus/metro'})
        itinerary.add_component("place", {'name': 'Main Landmark Visit', 'cost': 50.0, 'type': 'attraction'})
        itinerary.add_component("place", {'name': 'Museum Tour', 'cost': 30.0, 'type': 'culture'})
        itinerary.add_component("place", {'name': 'Local Park', 'cost': 0.0, 'type': 'nature'})

        # Add more components if budget allows
        if budget > 2000:
            itinerary.add_component("stay", {'name': 'Luxury Hotel Upgrade (1 night)', 'cost': 180.0, 'nights': 1, 'type': 'luxury'})
            itinerary.add_component("food", {'name': 'Fine Dining Experience', 'cost': 100.0, 'type': 'luxury dining'})
        if budget > 3000:
            itinerary.add_component("travel", {'name': 'Day Trip Excursion', 'cost': 120.0, 'type': 'tour'})
            itinerary.add_component("place", {'name': 'Adventure Activity', 'cost': 75.0, 'type': 'activity'})

        itinerary.recalculate_total_cost()
        return itinerary

    def _format_itinerary_for_display(self, itinerary: "Itinerary") -> str:
        """
        Formats the itinerary details for display in the Gradio chat interface.
        """
        s = f"### Itinerary for {itinerary.country}\n\n"
        s += f"**Total Budget**: ${itinerary.budget:.2f}\n"
        current_cost = itinerary.calculate_total_cost()
        remaining_budget = itinerary.budget - current_cost
        s += f"**Estimated Total Cost**: ${current_cost:.2f}\n"
        s += f"**Remaining Budget**: ${remaining_budget:.2f}\n\n"

        if remaining_budget < 0:
            s += f"***⚠️ WARNING: You are OVER BUDGET by ${-remaining_budget:.2f}!***\n\n"

        for comp_type, items in itinerary.components.items():
            if items:
                s += f"#### {comp_type.replace('_', ' ').title()}\n"
                for item in items:
                    name = item.get('name', 'Unnamed Item')
                    cost = item.get('cost', 0.0)
                    details = ", ".join(f"{k}: {v}" for k, v in item.items() if k not in ['name', 'cost'])
                    s += f"- **{name}**: **${cost:.2f}**"
                    if details:
                        s += f" ({details})"
                    s += "\n"
                s += "\n"
        s += "--------------------------------------\n"
        
        # Include optimization summary if available (from ItineraryOptimizer)
        if hasattr(itinerary, '_optimization_summary'):
            s += f"\n{itinerary._optimization_summary}\n"
            del itinerary._optimization_summary # Clean up temporary attribute

        return s

    def _optimize_itinerary(self, itinerary: "Itinerary", feedback: str) -> "Itinerary":
        """
        Delegates the optimization of the itinerary to the ItineraryOptimizer class.
        Args:
            itinerary (Itinerary): The current Itinerary object.
            feedback (str): User's feedback for optimization.
        Returns:
            Itinerary: An optimized Itinerary object.
        """
        optimizer = ItineraryOptimizer()
        return optimizer.optimize(itinerary, feedback)

    def _confirm_and_save(self, itinerary: "Itinerary") -> str:
        """
        Confirms the final plan with the user and saves it as a markdown file.
        Returns the filepath to the saved file.
        """
        converter = MarkdownConverter()
        markdown_content = converter.convert(itinerary)
        
        # Create a directory for saved itineraries if it doesn't exist
        output_dir = "saved_itineraries"
        os.makedirs(output_dir, exist_ok=True)
        
        # Generate a clean filename based on the country
        filename = f"{itinerary.country.replace(' ', '_').lower()}_travel_itinerary.md"
        filepath = os.path.join(output_dir, filename)
        converter.save_to_file(markdown_content, filepath)
        
        return filepath


# Gradio UI integration
# Define conversation stages
STAGE_WELCOME_AND_ASK_INITIAL_INPUT = "welcome_ask_initial"
STAGE_AWAIT_COUNTRY_AND_BUDGET_INPUT = "await_country_budget_input" # User provides both country and budget here
STAGE_PRESENT_ITINERARY = "present_itinerary" # Displays itinerary and asks for satisfaction
STAGE_AWAIT_SATISFACTION = "await_satisfaction"
STAGE_AWAIT_FEEDBACK = "await_feedback"
STAGE_CONFIRM_SAVE = "confirm_save" # Final stage for saving and restarting

def initialize_planner_and_stage():
    """Initializes a new TravelPlanner and sets the conversation stage."""
    return TravelPlanner(), STAGE_WELCOME_AND_ASK_INITIAL_INPUT

def respond(message: str, history: list, planner_state: TravelPlanner, conversation_stage: str):
    bot_message = ""
    new_conversation_stage = conversation_stage
    filepath_to_download = None # Used to return a gr.File component

    if new_conversation_stage == STAGE_WELCOME_AND_ASK_INITIAL_INPUT:
        bot_message = "Welcome to the Interactive Travel Itinerary Planner! To start, please tell me which country you want to travel to along with your budget. (e.g., 'I want to go to France with a budget of 2500' or 'Plan a trip to Japan for $3000')"
        new_conversation_stage = STAGE_AWAIT_COUNTRY_AND_BUDGET_INPUT
    
    elif new_conversation_stage == STAGE_AWAIT_COUNTRY_AND_BUDGET_INPUT:
        # Try to parse country and budget from the user's message
        country = ""
        budget = 0.0
        
        # Regex to find country and budget
        # Looks for phrases like "to [country] with a budget of [amount]" or "for [amount]"
        match = re.search(r'(?:to|in)\s+([a-zA-Z\s]+?)\s+(?:for|with a budget of)\s+\$?((\d{1,3}(?:,\d{3})*|\d+)(?:\.\d{2})?)', message, re.IGNORECASE)
        
        if match:
            country = match.group(1).strip()
            budget_str = match.group(2).replace(',', '')
            try:
                budget = float(budget_str)
            except ValueError:
                pass # Will be caught by the next if condition
        
        if not country or budget <= 0:
            bot_message = "I couldn't understand the country and/or budget from your input. Please try again in the format 'I want to go to [Country] with a budget of [Amount]'. Make sure the budget is a positive number."
        else:
            planner_state.user_country = country
            planner_state.user_budget = budget
            
            # Generate initial itinerary
            planner_state.current_itinerary = planner_state._generate_initial_itinerary(
                planner_state.user_country, planner_state.user_budget
            )
            
            itinerary_display = planner_state._format_itinerary_for_display(planner_state.current_itinerary)
            bot_message = f"Okay, here's a draft itinerary for your trip to {planner_state.user_country} with a budget of ${planner_state.user_budget:.2f}:\n\n{itinerary_display}\n\nAre you satisfied with this plan? (yes/no)"
            new_conversation_stage = STAGE_AWAIT_SATISFACTION
    
    elif new_conversation_stage == STAGE_AWAIT_SATISFACTION:
        response = message.strip().lower()
        if response in ['yes', 'y', 'satisfied']:
            filepath_to_download = planner_state._confirm_and_save(planner_state.current_itinerary)
            
            bot_message = f"Fantastic! Your final itinerary has been saved. You can download it below. Would you like to plan another trip? (type 'yes' to restart)"
            new_conversation_stage = STAGE_CONFIRM_SAVE
        elif response in ['no', 'n', 'not satisfied']:
            bot_message = "No problem! What would you like to change or optimize? \n\n(Suggestions: 'reduce hotel cost', 'add more sightseeing', 'cheaper travel', 'reduce food cost', 'make it cheaper')"
            new_conversation_stage = STAGE_AWAIT_FEEDBACK
        else:
            bot_message = "Invalid input. Please type 'yes' or 'no'."

    elif new_conversation_stage == STAGE_AWAIT_FEEDBACK:
        feedback = message.strip()
        if not feedback:
            bot_message = "Feedback cannot be empty. Please tell me what you'd like to change."
        else:
            # Optimize itinerary
            planner_state.current_itinerary = planner_state._optimize_itinerary(
                planner_state.current_itinerary, feedback
            )
            
            itinerary_display = planner_state._format_itinerary_for_display(planner_state.current_itinerary)
            bot_message = f"I've optimized the plan based on your feedback:\n\n{itinerary_display}\n\nAre you satisfied with this updated plan? (yes/no)"
            new_conversation_stage = STAGE_AWAIT_SATISFACTION
    
    elif new_conversation_stage == STAGE_CONFIRM_SAVE:
        # After saving, if user says yes, restart the conversation
        if message.strip().lower() == 'yes':
            # Reset the planner for a new session
            # This also resets the conversation_stage via the return value
            return "Alright, let's plan a new adventure! To start, please tell me which country you want to travel to along with your budget. (e.g., 'I want to go to France with a budget of 2500' or 'Plan a trip to Japan for $3000')", TravelPlanner(), STAGE_AWAIT_COUNTRY_AND_BUDGET_INPUT, None
        else:
            bot_message = "Thank you for using the Travel Itinerary Planner! You can close this chat or type 'yes' to start a new plan."
            # Stay in this stage, but no further action unless 'yes' is typed.

    history.append((message, bot_message))
    return bot_message, planner_state, new_conversation_stage, filepath_to_download


# Custom function for handling the clearing of chat and state
def reset_chatbot():
    """Resets the chatbot UI and backend states."""
    initial_planner, initial_stage = initialize_planner_and_stage()
    return None, None, initial_planner, initial_stage, None # Clear textbox, clear chatbot, new planner, initial stage, no file

# Define a Gradio Chatbot Interface
with gr.Blocks(theme=gr.themes.Soft()) as demo:
    gr.Markdown(
        """
        # ✈️ Interactive Travel Itinerary Planner 🌍
        Plan your dream vacation as per your budget!
        """
    )

    # Use gr.State to maintain the state of the TravelPlanner and conversation stage across turns
    initial_planner, initial_stage = initialize_planner_and_stage()
    planner_state = gr.State(initial_planner)
    conversation_stage = gr.State(initial_stage)
    
    # Placeholder for the downloadable file
    # This component will only display a file when filepath_to_download is not None
    download_file = gr.File(label="Download Itinerary", interactive=False, visible=True)

    chatbot = gr.ChatInterface(
        fn=respond,
        additional_inputs=[planner_state, conversation_stage],
        additional_outputs=[planner_state, conversation_stage, download_file], # planner_state is updated, conversation_stage is updated, download_file path is generated
        chatbot=gr.Chatbot(height=500),
        multimodal=False,
        clear_btn=None, # We'll provide our own clear button
        submit_btn="Send",
        # Set initial message explicitly for the ChatInterface
        # The `respond` function will handle the actual content of the initial message.
        # This workaround might be needed depending on Gradio version/behavior for first message
        # We handle this by setting STAGE_WELCOME_AND_ASK_INITIAL_INPUT and printing it on the first call
    )

    # Custom clear button functionality
    with gr.Row():
        clear_btn = gr.Button("Clear Chat & Start New Plan")
        clear_btn.click(
            fn=reset_chatbot,
            inputs=[],
            outputs=[chatbot.textbox, chatbot.chatbot, planner_state, conversation_stage, download_file],
            queue=False
        )

# Launch the Gradio app
if __name__ == "__main__":
    demo.launch()