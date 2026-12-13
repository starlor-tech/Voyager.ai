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
        
        print("\n--- Optimization Attempt ---")
        if optimization_successful:
            print("Optimization applied:")
            print(textwrap.indent(message, '  '))
        else:
            print("No specific optimization could be applied based on feedback. Consider trying different feedback.")
        
        if optimized_itinerary.calculate_total_cost() > optimized_itinerary.budget:
            print(f"Warning: Itinerary is still over budget by ${optimized_itinerary.calculate_total_cost() - optimized_itinerary.budget:.2f}.")
        else:
            print(f"Great! The itinerary is within budget. Remaining: ${optimized_itinerary.budget - optimized_itinerary.calculate_total_cost():.2f}.")
        print("----------------------------\n")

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
            print(f"Itinerary saved successfully to '{filename}'")
        except IOError as e:
            print(f"Error saving itinerary to file '{filename}': {e}")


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

    def run(self):
        """Starts and manages the interactive travel planning process."""
        print("Welcome to the Interactive Travel Itinerary Planner!")

        self.user_country, self.user_budget = self._get_user_initial_input()
        self.current_itinerary = self._generate_initial_itinerary(self.user_country, self.user_budget)

        satisfied = False
        while not satisfied:
            self._present_itinerary(self.current_itinerary)
            satisfied = self._get_user_satisfaction()
            if not satisfied:
                feedback = self._get_optimization_feedback()
                self.current_itinerary = self._optimize_itinerary(self.current_itinerary, feedback)
                # After optimization, present again to see if user is satisfied with changes
                print("\nPresenting optimized itinerary...")
            
        self._confirm_and_save(self.current_itinerary)
        print("\nThank you for using the Travel Itinerary Planner! Happy travels!")

    def _get_user_initial_input(self) -> tuple[str, float]:
        """
        Prompts the user to enter their desired travel country and budget.
        Returns:
            tuple[str, float]: A tuple containing the country name (string) and the budget (float).
        """
        country = input("Which country would you like to travel to? ").strip()
        while not country:
            print("Country cannot be empty. Please enter a valid country.")
            country = input("Which country would you like to travel to? ").strip()

        budget = 0.0
        while True:
            try:
                budget_str = input(f"What is your budget for traveling to {country}? (e.g., 2500): $")
                budget = float(budget_str)
                if budget <= 0:
                    print("Budget must be a positive number.")
                else:
                    break
            except ValueError:
                print("Invalid budget. Please enter a numeric value.")
        return country, budget

    def _generate_initial_itinerary(self, country: str, budget: float) -> "Itinerary":
        """
        Creates the first draft of the travel itinerary based on the user's country and budget.
        Args:
            country (str): The chosen travel country.
            budget (float): The user's total budget.
        Returns:
            Itinerary: An Itinerary object representing the initial travel plan.
        """
        print(f"\nPlanning an initial itinerary for {country} with a budget of ${budget:.2f}...")
        itinerary = Itinerary(country, budget)

        # Mock planning logic - In a real app, this would fetch data from APIs/DB
        # For simplicity, we'll create some default components
        itinerary.add_component("stay", {'name': 'Mid-range Hotel', 'cost': 150.0 * 5, 'nights': 5, 'type': 'hotel'}) # 5 nights
        itinerary.add_component("food", {'name': 'Daily Meals', 'cost': 40.0 * 5, 'days': 5, 'type': 'restaurants'}) # 5 days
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
        print("Initial itinerary generated.")
        return itinerary

    def _present_itinerary(self, itinerary: "Itinerary"):
        """
        Displays the current itinerary details to the user in a clear, readable format.
        Args:
            itinerary (Itinerary): The Itinerary object to be displayed.
        """
        print("\n" + "="*50)
        print("YOUR CURRENT TRAVEL ITINERARY".center(50))
        print("="*50 + "\n")
        print(itinerary)
        current_cost = itinerary.calculate_total_cost()
        remaining_budget = itinerary.budget - current_cost
        print(f"Total Estimated Cost: ${current_cost:.2f}")
        print(f"Your Initial Budget:  ${itinerary.budget:.2f}")
        print(f"Remaining Budget:     ${remaining_budget:.2f}")
        if remaining_budget < 0:
            print(f"*** WARNING: You are OVER BUDGET by ${-remaining_budget:.2f}! ***")
        print("\n" + "="*50 + "\n")


    def _get_user_satisfaction(self) -> bool:
        """
        Prompts the user to confirm if they are satisfied with the current itinerary.
        Returns:
            bool: True if the user is satisfied, False otherwise.
        """
        while True:
            response = input("Are you satisfied with this plan? (yes/no): ").strip().lower()
            if response in ['yes', 'y']:
                return True
            elif response in ['no', 'n']:
                return False
            else:
                print("Invalid input. Please type 'yes' or 'no'.")

    def _get_optimization_feedback(self) -> str:
        """
        Collects specific feedback from the user on what aspects of the plan need optimization.
        Returns:
            str: The user's feedback as a string.
        """
        print("\nWhat would you like to change or optimize?")
        print("Suggestions: 'reduce hotel cost', 'add more sightseeing', 'cheaper travel', 'reduce food cost', 'make it cheaper'")
        feedback = input("Your feedback: ").strip()
        while not feedback:
            print("Feedback cannot be empty. Please tell me what you'd like to change.")
            feedback = input("Your feedback: ").strip()
        return feedback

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
        Args:
            itinerary (Itinerary): The final Itinerary object.
        """
        print("\n--- Finalizing Itinerary ---")
        self._present_itinerary(itinerary)
        print("Your final itinerary is ready to be saved.")
        
        converter = MarkdownConverter()
        markdown_content = converter.convert(itinerary)
        
        # Generate a clean filename based on the country
        filename = f"{itinerary.country.replace(' ', '_').lower()}_travel_itinerary.md"
        converter.save_to_file(markdown_content, filename)
        print(f"Your full itinerary has been saved as '{filename}'.")


# === Module Entry Point ===
if __name__ == "__main__":
    planner = TravelPlanner()
    planner.run()