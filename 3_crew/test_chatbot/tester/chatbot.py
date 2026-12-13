import random
from typing import List, Dict, Optional, Any

# --- Dummy Data for Itinerary Generation ---
# This data simulates a backend knowledge base for various countries and budget tiers.
# The content will be selected and formatted into string descriptions for the itinerary.

_DEFAULT_TRIP_DAYS = 3 # Default trip duration if not influenced by budget tier

_ATTRACTIONS = {
    "france": {
        "budget": [
            "Eiffel Tower (view from Champ de Mars)",
            "Louvre Museum (exterior visit)",
            "Notre Dame Cathedral (exterior view)",
            "Walk along the Seine River",
            "Montmartre and Sacré-Cœur Basilica",
            "Jardin du Luxembourg",
            "Place de la Concorde"
        ],
        "mid-range": [
            "Eiffel Tower (summit access)",
            "Louvre Museum (ticketed entry)",
            "Palace of Versailles (day trip)",
            "Boat cruise on the Seine",
            "Musée d'Orsay",
            "Catacombs of Paris (ticketed entry)",
            "Sainte-Chapelle"
        ],
        "luxury": [
            "Private Eiffel Tower experience with dinner",
            "VIP access to Louvre Museum with guided tour",
            "Hot air balloon ride over Loire Valley",
            "Exclusive fashion district shopping tour with personal shopper",
            "Michelin-starred dining experience at Le Cinq",
            "Private guided tour of a Chateaux",
            "Opera Garnier performance"
        ]
    },
    "japan": {
        "budget": [
            "Senso-ji Temple & Nakamise-dori Market",
            "Shibuya Crossing & Hachiko Statue",
            "Meiji Jingu Shrine",
            "Ueno Park (museums exterior, stroll)",
            "Imperial Palace East Garden",
            "Harajuku street exploration (Takeshita Street)",
            "Asakusa district exploration"
        ],
        "mid-range": [
            "Tokyo Skytree (observation deck ticket)",
            "Ghibli Museum (advance booking essential)",
            "Robot Restaurant Show (Shinjuku)",
            "TeamLab Planets Tokyo",
            "Mount Fuji day trip (Hakone with cruise)",
            "Traditional tea ceremony experience",
            "Sumo Practice Viewing (seasonal)"
        ],
        "luxury": [
            "Private guided tour of Kyoto Geisha District",
            "Bullet train (Shinkansen) experience to Kyoto",
            "Omakase Sushi dinner with master chef",
            "Stay in a luxury Ryokan with private onsen",
            "Helicopter tour over Tokyo",
            "Visit to a Zen garden with meditation session",
            "Kimono wearing and photoshoot experience"
        ]
    },
    "italy": {
        "budget": [
            "Colosseum & Roman Forum (exterior walk)",
            "Trevi Fountain & Spanish Steps",
            "Pantheon (free entry)",
            "St. Peter's Basilica (Vatican City, free entry)",
            "Piazza Navona & Campo de' Fiori",
            "Walk along Ponte Vecchio (Florence)",
            "Explore canals of Venice"
        ],
        "mid-range": [
            "Colosseum & Roman Forum (ticketed tour)",
            "Vatican Museums & Sistine Chapel (ticketed entry)",
            "Uffizi Gallery (Florence, timed entry)",
            "Gondola ride (Venice)",
            "Pompeii day trip with guided tour",
            "Cooking class (Bologna or Rome)",
            "Boat tour to Capri (from Naples)"
        ],
        "luxury": [
            "Private tour of Vatican City after hours",
            "Exclusive access to ancient Roman sites (e.g., Domus Aurea)",
            "Luxury yacht cruise along Amalfi Coast",
            "Hot air balloon ride over Tuscany with prosecco",
            "Private Venetian mask making workshop",
            "Opera night in Verona Arena (seasonal)",
            "Exclusive truffle hunting experience"
        ]
    }
}

_ACCOMMODATION = {
    "france": {
        "budget": "Budget Hostel in city center (e.g., Generator Paris)",
        "mid-range": "3-star Hotel with amenities (e.g., Ibis, Novotel)",
        "luxury": "5-star Luxury Hotel (e.g., Ritz Paris, Four Seasons George V)"
    },
    "japan": {
        "budget": "Capsule Hotel or Business Hotel",
        "mid-range": "Ryokan (traditional inn) or Boutique Hotel",
        "luxury": "Luxury Hotel (e.g., Imperial Hotel Tokyo, Park Hyatt Tokyo)"
    },
    "italy": {
        "budget": "Guesthouse or Hostel (e.g., Generator Rome)",
        "mid-range": "Boutique Hotel or Agriturismo stay",
        "luxury": "Historic Palace Hotel or Villa (e.g., Hotel Eden Rome, The Gritti Palace Venice)"
    }
}

_FOOD_OPTIONS = {
    "france": {
        "budget": [
            "Baguette sandwich and coffee for breakfast",
            "Crepes from a street vendor for lunch",
            "Local boulangerie pastries and light dinner",
            "Falafel or Kebab street food for dinner"
        ],
        "mid-range": [
            "Traditional French bistro meal",
            "Cheese and wine tasting experience",
            "Brasserie lunch/dinner with classic dishes",
            "Casual dining with local specialties like steak-frites"
        ],
        "luxury": [
            "Michelin-starred restaurant dinner",
            "Gourmet tasting menu at a top restaurant",
            "Private chef experience at a rented villa",
            "High-end patisserie desserts and champagne"
        ]
    },
    "japan": {
        "budget": [
            "Ramen or Udon bowl for lunch",
            "Onigiri and bento from convenience store for dinner",
            "Takoyaki or Okonomiyaki street food",
            "Curry rice or Gyoza at a casual eatery"
        ],
        "mid-range": [
            "Sushi train experience",
            "Izakaya dinner (Japanese pub food with small dishes)",
            "Tempura set meal at a specialty restaurant",
            "Soba or Udon specialty restaurant"
        ],
        "luxury": [
            "Omakase Sushi dinner with a master chef",
            "Kobe or Wagyu Beef Teppanyaki experience",
            "Kaiseki Ryori (multi-course fine dining)",
            "Exclusive Sake tasting with food pairing"
        ]
    },
    "italy": {
        "budget": [
            "Pizza al taglio or Panini for lunch",
            "Gelato from a local shop",
            "Espresso and Cornetto for breakfast",
            "Street food like Supplí or Arancini for a quick bite"
        ],
        "mid-range": [
            "Trattoria dinner with fresh pasta and local wine",
            "Authentic Neapolitan pizza experience",
            "Wine tasting in Tuscany or Piedmont",
            "Seafood pasta by the coast (e.g., Amalfi)"
        ],
        "luxury": [
            "Fine dining Italian restaurant with regional specialties",
            "Truffle hunting and gourmet meal",
            "Private cooking class with a local chef",
            "Exclusive wine estate tour and tasting in Chianti"
        ]
    }
}

_TRANSPORTATION_NOTES = {
    "france": "Utilize Paris Metro and high-speed TGV trains for inter-city travel within France. Consider walking in historic centers.",
    "japan": "Extensive use of the Japan Rail Pass for Bullet Trains (Shinkansen) and efficient local subway systems in major cities.",
    "italy": "Inter-city trains are efficient and connect major cities. Local buses/trams are common in towns. Walking is ideal in historic centers."
}


class TravelPlanner:
    """
    A class to plan, optimize, and export travel itineraries.

    The itinerary is structured by days, with morning, afternoon, evening activities,
    accommodation, and food details for each day.
    """

    def __init__(self):
        """
        Initializes a new TravelPlanner instance with an empty state.
        """
        self._country: Optional[str] = None
        self._budget: Optional[float] = None
        self._current_itinerary: Optional[Dict[str, Any]] = None
        self._feedback_history: List[str] = []

    def set_trip_details(self, country: str, budget: float) -> None:
        """
        Sets the user's preferred travel country and budget.
        This must be called before planning an itinerary.

        Args:
            country (str): The country the user wants to travel to (e.g., "France", "Japan").
            budget (float): The maximum budget allocated by the user for the trip.
        """
        self._country = country.lower()  # Standardize country name for internal use
        self._budget = budget
        # Reset current itinerary and feedback when new trip details are set
        self._current_itinerary = None
        self._feedback_history = []
        # print(f"Trip details set for {country.capitalize()} with a budget of ${budget:,.2f}.") # For debugging

    def _get_budget_tier(self) -> str:
        """
        Determines the budget tier ("budget", "mid-range", "luxury") based on the set budget.

        Returns:
            str: The determined budget tier.
        Raises:
            ValueError: If budget is not set.
        """
        if self._budget is None:
            raise ValueError("Budget is not set.")
        if self._budget < 1000:
            return "budget"
        elif 1000 <= self._budget < 3000:
            return "mid-range"
        else:
            return "luxury"

    def _fetch_attractions(self, country: str, budget_tier: str) -> List[str]:
        """
        Simulates fetching a list of tourist attractions for the given country and budget tier.

        Args:
            country (str): The target country (lowercase).
            budget_tier (str): The budget tier ("budget", "mid-range", "luxury").

        Returns:
            List[str]: A list of attraction names/descriptions.
        """
        # Fallback to 'france' data if country not found, then to an empty list
        return _ATTRACTIONS.get(country, {}).get(budget_tier, _ATTRACTIONS.get("france", {}).get(budget_tier, []))

    def _suggest_accommodation(self, country: str, budget_tier: str) -> str:
        """
        Simulates suggesting suitable accommodation for the given country and budget tier.

        Args:
            country (str): The target country (lowercase).
            budget_tier (str): The budget tier ("budget", "mid-range", "luxury").

        Returns:
            str: A description of the suggested accommodation.
        """
        return _ACCOMMODATION.get(country, {}).get(budget_tier, _ACCOMMODATION.get("france", {}).get(budget_tier, "Standard Hotel"))

    def _suggest_food_options(self, country: str, budget_tier: str) -> List[str]:
        """
        Simulates suggesting food options for the given country and budget tier.

        Args:
            country (str): The target country (lowercase).
            budget_tier (str): The budget tier ("budget", "mid-range", "luxury").

        Returns:
            List[str]: A list of food descriptions.
        """
        return _FOOD_OPTIONS.get(country, {}).get(budget_tier, _FOOD_OPTIONS.get("france", {}).get(budget_tier, []))

    def _get_general_transportation_note(self, country: str) -> str:
        """
        Provides a general note about transportation for the given country.

        Args:
            country (str): The target country (lowercase).

        Returns:
            str: A general transportation note.
        """
        return _TRANSPORTATION_NOTES.get(country, "Utilize local public transport and inter-city travel options.")

    def generate_itinerary(self) -> Dict[str, Any]:
        """
        Generates an initial travel itinerary based on the set country and budget.
        It leverages internal helper methods to fetch and suggest various itinerary components.

        Returns:
            dict: The initial itinerary adhering to the specified format.
        Raises:
            ValueError: If `_country` or `_budget` are not set.
        """
        if self._country is None or self._budget is None:
            raise ValueError("Country and budget must be set before generating an itinerary.")

        budget_tier = self._get_budget_tier()
        country_display = self._country.capitalize()

        itinerary = {
            "country": country_display,
            "budget": self._budget,
            "days": []
        }

        # Determine number of days based on budget tier for more varied initial plans
        if budget_tier == "mid-range":
            num_days = 4
        elif budget_tier == "luxury":
            num_days = 5
        else: # budget tier
            num_days = _DEFAULT_TRIP_DAYS

        # Consistent stay for all days in the itinerary
        stay_suggestion = self._suggest_accommodation(self._country, budget_tier)
        
        # Get all potential activities and food for the trip, then distribute
        potential_attractions = self._fetch_attractions(self._country, budget_tier)
        random.shuffle(potential_attractions) # Shuffle for variety in initial plan
        potential_food = self._suggest_food_options(self._country, budget_tier)
        random.shuffle(potential_food) # Shuffle for variety

        activity_idx = 0
        food_idx = 0

        for day_num in range(1, num_days + 1):
            day_plan = {
                "day": day_num,
                "morning": "",
                "afternoon": "",
                "evening": "",
                "stay": stay_suggestion,
                "food": ""
            }

            # Assign attractions, ensuring variety and handling exhaustion of options
            activities_for_day = []
            for _ in range(3): # Try to fill morning, afternoon, evening
                if activity_idx < len(potential_attractions):
                    activities_for_day.append(potential_attractions[activity_idx])
                    activity_idx += 1
                else:
                    # If we run out, reshuffle and restart picking or use generic
                    random.shuffle(potential_attractions)
                    activity_idx = 0
                    if potential_attractions:
                        activities_for_day.append(potential_attractions[activity_idx])
                        activity_idx += 1
                    else:
                        activities_for_day.append("Relaxation or local exploration") # Fallback if no attractions at all
            
            # Fill morning, afternoon, evening slots
            day_plan["morning"] = activities_for_day[0] if len(activities_for_day) > 0 else "Leisurely start"
            day_plan["afternoon"] = activities_for_day[1] if len(activities_for_day) > 1 else "Explore local area"
            day_plan["evening"] = activities_for_day[2] if len(activities_for_day) > 2 else "Enjoy local culture"

            # Assign food options
            food_for_day = []
            for _ in range(2): # Aim for 2 food mentions per day (e.g., lunch & dinner)
                if food_idx < len(potential_food):
                    food_for_day.append(potential_food[food_idx])
                    food_idx += 1
                else:
                    random.shuffle(potential_food)
                    food_idx = 0
                    if potential_food:
                        food_for_day.append(potential_food[food_idx])
                        food_idx += 1
                    else:
                        food_for_day.append("Local cuisine experience") # Fallback
            
            day_plan["food"] = ", ".join(food_for_day) if food_for_day else "Varied local cuisine"

            itinerary["days"].append(day_plan)
        
        # Add a general transportation note to the last day's evening activity
        general_transport_note = self._get_general_transportation_note(self._country)
        if itinerary["days"]:
            last_day_evening = itinerary["days"][-1]["evening"]
            itinerary["days"][-1]["evening"] = f"{last_day_evening}. {general_transport_note}"
        
        self._current_itinerary = itinerary
        return self._current_itinerary

    def optimize_itinerary(self, feedback: str) -> Dict[str, Any]:
        """
        Takes user feedback to optimize the existing itinerary.
        The optimization strategy is deterministic based on keywords:
        - "expensive" or "cost": Suggests cheaper alternatives.
        - "more activities" or "bored": Attempts to add more attractions or replace generic ones.
        - Otherwise: Attempts a general re-balancing (e.g., shuffling activities).

        Args:
            feedback (str): User's natural language feedback on the current itinerary.

        Returns:
            dict: The newly optimized itinerary adhering to the specified format.
        Raises:
            ValueError: If `_current_itinerary` is `None` (no itinerary to optimize).
        """
        if self._current_itinerary is None:
            raise ValueError("No itinerary generated yet. Call generate_itinerary() first.")

        self._feedback_history.append(feedback)
        feedback_lower = feedback.lower()
        current_country = self._current_itinerary["country"].lower()
        current_budget_tier = self._get_budget_tier() # Recalculate tier based on original budget

        optimized_itinerary = self._current_itinerary.copy() # Start with a copy to modify

        if "expensive" in feedback_lower or "cost" in feedback_lower:
            # print("Optimizing for cost...") # For debugging
            # Try to downgrade budget tier for suggestions
            if current_budget_tier == "luxury":
                new_budget_tier = "mid-range"
            elif current_budget_tier == "mid-range":
                new_budget_tier = "budget"
            else: # Already budget, try to find cheaper generic alternatives
                new_budget_tier = "budget" # Stay in budget tier but use more generic/cheaper options
            
            # Re-suggest accommodation and food with potentially lower tier options
            new_stay_suggestion = self._suggest_accommodation(current_country, new_budget_tier)
            potential_food_options = self._suggest_food_options(current_country, new_budget_tier)
            
            for day_plan in optimized_itinerary["days"]:
                day_plan["stay"] = new_stay_suggestion
                day_plan["food"] = random.choice(potential_food_options) if potential_food_options else "Budget-friendly local street food"
                
                # Make activities more generic or suggest free alternatives if possible
                day_plan["morning"] = day_plan["morning"].replace("(summit access)", "(exterior view)").replace("(ticketed entry)", "(exterior visit)").replace("(day trip)", "(local visit)").replace("Private ", "General ")
                day_plan["afternoon"] = day_plan["afternoon"].replace("(summit access)", "(exterior view)").replace("(ticketed entry)", "(exterior visit)").replace("(day trip)", "(local visit)").replace("Private ", "General ")
                day_plan["evening"] = day_plan["evening"].replace("(summit access)", "(exterior view)").replace("(ticketed entry)", "(exterior visit)").replace("(day trip)", "(local visit)").replace("Private ", "General ")

        elif "more activities" in feedback_lower or "bored" in feedback_lower:
            # print("Optimizing for more activities...") # For debugging
            extra_activities = self._fetch_attractions(current_country, current_budget_tier)
            random.shuffle(extra_activities)
            activity_counter = 0

            for day_plan in optimized_itinerary["days"]:
                # Replace generic entries with specific attractions if available
                if "leisurely start" in day_plan["morning"].lower() or "relax" in day_plan["morning"].lower():
                    if activity_counter < len(extra_activities):
                        day_plan["morning"] = extra_activities[activity_counter]
                        activity_counter += 1
                if "explore local area" in day_plan["afternoon"].lower() or "relax" in day_plan["afternoon"].lower():
                    if activity_counter < len(extra_activities):
                        day_plan["afternoon"] = extra_activities[activity_counter]
                        activity_counter += 1
                if "enjoy local culture" in day_plan["evening"].lower() or "relax" in day_plan["evening"].lower():
                    if activity_counter < len(extra_activities):
                        day_plan["evening"] = extra_activities[activity_counter]
                        activity_counter += 1
                
                # If still more activities available, append to existing activities if not too long
                if activity_counter < len(extra_activities):
                    if len(day_plan["morning"]) < 70 and " & " not in day_plan["morning"]: # Avoid excessively long strings
                        day_plan["morning"] += f" & {extra_activities[activity_counter]}"
                        activity_counter += 1
                    elif activity_counter < len(extra_activities) and len(day_plan["afternoon"]) < 70 and " & " not in day_plan["afternoon"]:
                        day_plan["afternoon"] += f" & {extra_activities[activity_counter]}"
                        activity_counter += 1

        else: # General re-balancing / minor tweaks for other feedback
            # print("General itinerary re-balancing...") # For debugging
            # A simple re-balance could be to shuffle activities for each day or replace one slot
            potential_attractions = self._fetch_attractions(current_country, current_budget_tier)
            random.shuffle(potential_attractions)
            attr_idx = 0
            for day_plan in optimized_itinerary["days"]:
                # Just re-assign one slot (e.g., afternoon) for demonstration
                if attr_idx < len(potential_attractions):
                    day_plan["afternoon"] = potential_attractions[attr_idx]
                    attr_idx += 1
                else: # Loop back if attractions run out
                    attr_idx = 0
                    if potential_attractions:
                         day_plan["afternoon"] = potential_attractions[attr_idx]
                         attr_idx += 1
        
        self._current_itinerary = optimized_itinerary
        return self._current_itinerary

    def export_markdown(self) -> str:
        """
        Confirms the current itinerary and generates its markdown representation.

        Returns:
            str: A markdown formatted string of the confirmed itinerary.
        Raises:
            ValueError: If `_current_itinerary` is `None` (no itinerary to confirm).
        """
        if self._current_itinerary is None:
            raise ValueError("No itinerary generated yet. Call generate_itinerary() first.")

        return self._generate_markdown_output(self._current_itinerary)

    def _generate_markdown_output(self, itinerary_data: Dict[str, Any]) -> str:
        """
        Converts a structured itinerary dictionary (in the Hard Requirement format)
        into a human-readable markdown string.

        Args:
            itinerary_data (dict): An itinerary dictionary.

        Returns:
            str: The markdown representation of the itinerary.
        """
        markdown_output = []
        country = itinerary_data["country"]
        budget = itinerary_data["budget"]

        markdown_output.append(f"# Travel Itinerary for {country.capitalize()}")
        markdown_output.append(f"## Budget: ${budget:,.2f}\n")

        for day_plan in itinerary_data["days"]:
            markdown_output.append(f"### Day {day_plan['day']}")
            markdown_output.append(f"- **Morning:** {day_plan['morning']}")
            markdown_output.append(f"- **Afternoon:** {day_plan['afternoon']}")
            markdown_output.append(f"- **Evening:** {day_plan['evening']}")
            markdown_output.append(f"- **Stay:** {day_plan['stay']}")
            markdown_output.append(f"- **Food:** {day_plan['food']}\n")

        markdown_output.append("---")
        if self._feedback_history:
            markdown_output.append("## Optimization History (Feedback Received):")
            for i, feedback in enumerate(self._feedback_history):
                markdown_output.append(f"- Feedback {i+1}: \"{feedback}\"")
            markdown_output.append("") # Empty line for spacing

        markdown_output.append("Enjoy your trip!")
        return "\n".join(markdown_output)
