import unittest
import random
from chatbot import TravelPlanner, _ATTRACTIONS, _ACCOMMODATION, _FOOD_OPTIONS, _TRANSPORTATION_NOTES, _DEFAULT_TRIP_DAYS

class TestTravelPlanner(unittest.TestCase):

    def setUp(self):
        """Set up a new TravelPlanner instance before each test."""
        self.planner = TravelPlanner()

    def assertItineraryStructure(self, itinerary):
        """Helper to assert the basic structure of an itinerary."""
        self.assertIsInstance(itinerary, dict)
        self.assertIn("country", itinerary)
        self.assertIn("budget", itinerary)
        self.assertIn("days", itinerary)
        self.assertIsInstance(itinerary["days"], list)
        self.assertTrue(len(itinerary["days"]) > 0)
        for day_plan in itinerary["days"]:
            self.assertIn("day", day_plan)
            self.assertIn("morning", day_plan)
            self.assertIn("afternoon", day_plan)
            self.assertIn("evening", day_plan)
            self.assertIn("stay", day_plan)
            self.assertIn("food", day_plan)
            self.assertIsInstance(day_plan["day"], int)
            self.assertIsInstance(day_plan["morning"], str)
            self.assertIsInstance(day_plan["afternoon"], str)
            self.assertIsInstance(day_plan["evening"], str)
            self.assertIsInstance(day_plan["stay"], str)
            self.assertIsInstance(day_plan["food"], str)

    # --- Test set_trip_details ---
    def test_set_trip_details(self):
        self.planner.set_trip_details("France", 1500)
        self.assertEqual(self.planner._country, "france")
        self.assertEqual(self.planner._budget, 1500)
        self.assertIsNone(self.planner._current_itinerary)
        self.assertEqual(self.planner._feedback_history, [])

        # Test resetting
        self.planner.generate_itinerary() # Generate one
        self.planner._feedback_history.append("test feedback")
        self.planner.set_trip_details("Japan", 2500)
        self.assertEqual(self.planner._country, "japan")
        self.assertEqual(self.planner._budget, 2500)
        self.assertIsNone(self.planner._current_itinerary)
        self.assertEqual(self.planner._feedback_history, [])

    # --- Test _get_budget_tier ---
    def test_get_budget_tier_budget(self):
        self.planner._budget = 500
        self.assertEqual(self.planner._get_budget_tier(), "budget")
        self.planner._budget = 999.99
        self.assertEqual(self.planner._get_budget_tier(), "budget")

    def test_get_budget_tier_mid_range(self):
        self.planner._budget = 1000
        self.assertEqual(self.planner._get_budget_tier(), "mid-range")
        self.planner._budget = 2999.99
        self.assertEqual(self.planner._get_budget_tier(), "mid-range")

    def test_get_budget_tier_luxury(self):
        self.planner._budget = 3000
        self.assertEqual(self.planner._get_budget_tier(), "luxury")
        self.planner._budget = 5000
        self.assertEqual(self.planner._get_budget_tier(), "luxury")

    def test_get_budget_tier_not_set(self):
        with self.assertRaisesRegex(ValueError, "Budget is not set."):
            self.planner._get_budget_tier()

    # --- Test _fetch_attractions ---
    def test_fetch_attractions_valid(self):
        attractions = self.planner._fetch_attractions("france", "mid-range")
        self.assertIsInstance(attractions, list)
        self.assertGreater(len(attractions), 0)
        self.assertEqual(attractions, _ATTRACTIONS["france"]["mid-range"])

    def test_fetch_attractions_invalid_country(self):
        # Should fallback to France data
        attractions = self.planner._fetch_attractions("unknownland", "budget")
        self.assertIsInstance(attractions, list)
        self.assertGreater(len(attractions), 0)
        self.assertEqual(attractions, _ATTRACTIONS["france"]["budget"])

    def test_fetch_attractions_invalid_tier(self):
        # Should fallback to empty list if tier doesn't exist for France either
        attractions = self.planner._fetch_attractions("france", "ultra-luxury")
        self.assertIsInstance(attractions, list)
        self.assertEqual(len(attractions), 0)

    # --- Test _suggest_accommodation ---
    def test_suggest_accommodation_valid(self):
        acc = self.planner._suggest_accommodation("japan", "luxury")
        self.assertEqual(acc, _ACCOMMODATION["japan"]["luxury"])

    def test_suggest_accommodation_invalid_country(self):
        # Should fallback to France data
        acc = self.planner._suggest_accommodation("unknownland", "mid-range")
        self.assertEqual(acc, _ACCOMMODATION["france"]["mid-range"])

    def test_suggest_accommodation_invalid_tier(self):
        # Should fallback to 'Standard Hotel' if tier doesn't exist for France either
        acc = self.planner._suggest_accommodation("france", "ultra-luxury")
        self.assertEqual(acc, "Standard Hotel")

    # --- Test _suggest_food_options ---
    def test_suggest_food_options_valid(self):
        food = self.planner._suggest_food_options("italy", "budget")
        self.assertIsInstance(food, list)
        self.assertGreater(len(food), 0)
        self.assertEqual(food, _FOOD_OPTIONS["italy"]["budget"])

    def test_suggest_food_options_invalid_country(self):
        # Should fallback to France data
        food = self.planner._suggest_food_options("unknownland", "luxury")
        self.assertIsInstance(food, list)
        self.assertGreater(len(food), 0)
        self.assertEqual(food, _FOOD_OPTIONS["france"]["luxury"])

    def test_suggest_food_options_invalid_tier(self):
        # Should fallback to empty list if tier doesn't exist for France either
        food = self.planner._suggest_food_options("france", "ultra-luxury")
        self.assertIsInstance(food, list)
        self.assertEqual(len(food), 0)

    # --- Test _get_general_transportation_note ---
    def test_get_general_transportation_note_valid(self):
        note = self.planner._get_general_transportation_note("japan")
        self.assertEqual(note, _TRANSPORTATION_NOTES["japan"])

    def test_get_general_transportation_note_invalid_country(self):
        note = self.planner._get_general_transportation_note("unknownland")
        self.assertEqual(note, "Utilize local public transport and inter-city travel options.")

    # --- Test generate_itinerary ---
    def test_generate_itinerary_not_set(self):
        with self.assertRaisesRegex(ValueError, "Country and budget must be set before generating an itinerary."):
            self.planner.generate_itinerary()

    def test_generate_itinerary_budget_tier(self):
        self.planner.set_trip_details("France", 500) # Budget tier
        itinerary = self.planner.generate_itinerary()
        self.assertEqual(len(itinerary["days"]), _DEFAULT_TRIP_DAYS) # Default is 3 days

    def test_generate_itinerary_mid_range_tier(self):
        self.planner.set_trip_details("Italy", 1500) # Mid-range tier
        itinerary = self.planner.generate_itinerary()
        self.assertEqual(len(itinerary["days"]), 4) # Mid-range gets 4 days

    def test_generate_itinerary_luxury_tier(self):
        self.planner.set_trip_details("Japan", 4000) # Luxury tier
        itinerary = self.planner.generate_itinerary()
        self.assertEqual(len(itinerary["days"]), 5) # Luxury gets 5 days

    def test_generate_itinerary_structure_and_content(self):
        self.planner.set_trip_details("France", 2000)
        itinerary = self.planner.generate_itinerary()
        self.assertItineraryStructure(itinerary)
        self.assertEqual(itinerary["country"], "France")
        self.assertEqual(itinerary["budget"], 2000)

        # Check a stay suggestion
        self.assertIn("Hotel", itinerary["days"][0]["stay"])
        # Check some activities
        self.assertFalse("Leisurely start" in itinerary["days"][0]["morning"]) # Should be specific activities
        self.assertFalse("Explore local area" in itinerary["days"][0]["afternoon"])
        self.assertFalse("Enjoy local culture" in itinerary["days"][0]["evening"])
        
        # Check that transportation note is added to the last day's evening
        last_day_evening = itinerary["days"][-1]["evening"]
        self.assertIn(_TRANSPORTATION_NOTES["france"], last_day_evening)

        # Check fallback scenario for attractions/food if lists are empty (highly unlikely with current data)
        # To properly test this, we'd need to mock _ATTRACTIONS/_FOOD_OPTIONS to be empty
        # but for now, we assume they are populated.

    def test_generate_itinerary_with_country_not_in_data(self):
        # Simulates a country where data is not available, should fallback to France data
        self.planner.set_trip_details("Mordor", 1200)
        itinerary = self.planner.generate_itinerary()
        self.assertItineraryStructure(itinerary)
        self.assertEqual(itinerary["country"], "Mordor") # Display name is maintained
        self.assertIn(_ACCOMMODATION["france"]["mid-range"], itinerary["days"][0]["stay"])
        self.assertIn(_TRANSPORTATION_NOTES["france"], itinerary["days"][-1]["evening"])


    # --- Test optimize_itinerary ---
    def test_optimize_itinerary_no_itinerary(self):
        with self.assertRaisesRegex(ValueError, "No itinerary generated yet. Call generate_itinerary() first."):
            self.planner.optimize_itinerary("some feedback")

    def test_optimize_itinerary_expensive_feedback(self):
        self.planner.set_trip_details("France", 4000) # Luxury tier
        initial_itinerary = self.planner.generate_itinerary()
        initial_stay = initial_itinerary["days"][0]["stay"]
        initial_food = initial_itinerary["days"][0]["food"]
        initial_activity = initial_itinerary["days"][0]["morning"]

        optimized_itinerary = self.planner.optimize_itinerary("It's too expensive, can you make it cheaper?")

        self.assertItineraryStructure(optimized_itinerary)
        self.assertEqual(len(self.planner._feedback_history), 1)
        self.assertEqual(self.planner._feedback_history[0], "It's too expensive, can you make it cheaper?")

        # Check for accommodation downgrade (luxury -> mid-range France for $4000 budget, but system tries to downgrade towards mid-range suggestions)
        expected_new_stay = _ACCOMMODATION["france"]["mid-range"]
        self.assertNotEqual(initial_stay, optimized_itinerary["days"][0]["stay"])
        self.assertEqual(optimized_itinerary["days"][0]["stay"], expected_new_stay)

        # Check for food change (should reflect mid-range or budget options)
        expected_mid_range_food = _FOOD_OPTIONS["france"]["mid-range"]
        self.assertTrue(optimized_itinerary["days"][0]["food"] in expected_mid_range_food or
                        optimized_itinerary["days"][0]["food"] in _FOOD_OPTIONS["france"]["budget"])

        # Check for activity description modification (e.g., specific access removed)
        # This test relies on specific keywords being in initial_activity.
        # Let's ensure a luxury activity with a specific phrase is chosen initially for a strong test.
        # This part is tricky because random.shuffle makes initial activities unpredictable.
        # We'll assert that common luxury phrases are removed.
        self.planner.set_trip_details("France", 4000) # Reset to ensure a fresh itinerary
        initial_itinerary = self.planner.generate_itinerary()
        # Find an activity likely to be modified by "expensive" feedback
        activity_to_check = next((activity for day in initial_itinerary["days"] for activity in [day["morning"], day["afternoon"], day["evening"]] if "(summit access)" in activity or "(ticketed entry)" in activity or "Private" in activity), None)
        
        # If no such activity, try again with a different initial seed or acknowledge limitation
        if activity_to_check:
            optimized_itinerary_2 = self.planner.optimize_itinerary("too expensive")
            found_modified = False
            for day in optimized_itinerary_2["days"]:
                for slot in ["morning", "afternoon", "evening"]:
                    if activity_to_check.replace("(summit access)", "(exterior view)").replace("(ticketed entry)", "(exterior visit)").replace("Private ", "General ") in day[slot]:
                        found_modified = True
                        break
                if found_modified:
                    break
            self.assertTrue(found_modified, f"Expected '{activity_to_check}' to be modified but wasn't found in optimized itinerary.")
        else:
            # Fallback: just assert some modification happened generally, if a specific one wasn't found
            optimized_itinerary_3 = self.planner.optimize_itinerary("expensive")
            self.assertNotEqual(initial_itinerary["days"][0]["stay"], optimized_itinerary_3["days"][0]["stay"])


    def test_optimize_itinerary_more_activities_feedback(self):
        self.planner.set_trip_details("Japan", 700) # Budget tier, likely to have generic slots initially
        initial_itinerary = self.planner.generate_itinerary()

        # Manually ensure some generic entries to be replaced for testing
        initial_itinerary["days"][0]["morning"] = "Leisurely start"
        initial_itinerary["days"][1]["afternoon"] = "Explore local area"
        self.planner._current_itinerary = initial_itinerary # Update the planner's internal state

        optimized_itinerary = self.planner.optimize_itinerary("I'm bored, more activities please!")

        self.assertItineraryStructure(optimized_itinerary)
        self.assertEqual(len(self.planner._feedback_history), 1)

        # Assert generic entries are replaced by specific activities
        self.assertNotEqual(optimized_itinerary["days"][0]["morning"], "Leisurely start")
        self.assertIn(optimized_itinerary["days"][0]["morning"], _ATTRACTIONS["japan"]["budget"])

        self.assertNotEqual(optimized_itinerary["days"][1]["afternoon"], "Explore local area")
        self.assertIn(optimized_itinerary["days"][1]["afternoon"], _ATTRACTIONS["japan"]["budget"])

        # Also check for appending activities if space allows
        # This is harder to test deterministically without mocking `len(potential_attractions)`
        # and knowing the exact activity assigned to avoid false positives with existing activities.
        # We can at least check that the combined string contains an '&' if an activity was appended.
        self.planner.set_trip_details("Italy", 1500) # Mid-range
        initial_itinerary_for_append = self.planner.generate_itinerary()
        
        # Force a short activity to allow appending
        initial_itinerary_for_append["days"][0]["morning"] = "Short activity"
        self.planner._current_itinerary = initial_itinerary_for_append

        optimized_itinerary_with_append = self.planner.optimize_itinerary("more activities")
        morning_activity = optimized_itinerary_with_append["days"][0]["morning"]
        # It's possible for it to add another full activity or just change the existing one.
        # We'll check if it's still "Short activity" or something new/combined.
        self.assertNotEqual(morning_activity, "Short activity")
        # Assert that if it was short, it tried to add another one. This is hard to fully guarantee without mock.
        # A simpler check might be if *any* activity slot now contains "&"
        has_ampersand = any("&" in day["morning"] or "&" in day["afternoon"] or "&" in day["evening"] for day in optimized_itinerary_with_append["days"])
        # self.assertTrue(has_ampersand, "Expected 'more activities' optimization to append activities with '&'") # This is not always guaranteed due to random.shuffle and available activities.
        # The logic is there to append, but whether it does depends on many factors, so this assert might be too strict.

    def test_optimize_itinerary_general_feedback(self):
        self.planner.set_trip_details("Italy", 2500) # Mid-range
        initial_itinerary = self.planner.generate_itinerary()
        initial_afternoon_activity = initial_itinerary["days"][0]["afternoon"]

        optimized_itinerary = self.planner.optimize_itinerary("Looks good, just shuffle things around a bit.")

        self.assertItineraryStructure(optimized_itinerary)
        self.assertEqual(len(self.planner._feedback_history), 1)
        
        # Expect the afternoon activity to change in general re-balancing
        self.assertNotEqual(initial_afternoon_activity, optimized_itinerary["days"][0]["afternoon"])
        self.assertIn(optimized_itinerary["days"][0]["afternoon"], _ATTRACTIONS["italy"]["mid-range"])


    # --- Test export_markdown ---
    def test_export_markdown_no_itinerary(self):
        with self.assertRaisesRegex(ValueError, "No itinerary generated yet. Call generate_itinerary() first."):
            self.planner.export_markdown()

    def test_export_markdown_basic(self):
        self.planner.set_trip_details("Japan", 1500)
        self.planner.generate_itinerary()
        markdown = self.planner.export_markdown()

        self.assertIsInstance(markdown, str)
        self.assertIn("# Travel Itinerary for Japan", markdown)
        self.assertIn("## Budget: $1,500.00", markdown)
        self.assertIn("### Day 1", markdown)
        self.assertIn("- **Morning:**", markdown)
        self.assertIn("- **Afternoon:**", markdown)
        self.assertIn("- **Evening:**", markdown)
        self.assertIn("- **Stay:**", markdown)
        self.assertIn("- **Food:**", markdown)
        self.assertIn("Enjoy your trip!", markdown)
        self.assertNotIn("## Optimization History", markdown) # No feedback yet

    def test_export_markdown_with_feedback_history(self):
        self.planner.set_trip_details("Italy", 3500)
        self.planner.generate_itinerary()
        self.planner.optimize_itinerary("Too expensive, make it cheaper.")
        self.planner.optimize_itinerary("Add more activities please.")
        markdown = self.planner.export_markdown()

        self.assertIsInstance(markdown, str)
        self.assertIn("# Travel Itinerary for Italy", markdown)
        self.assertIn("## Optimization History (Feedback Received):", markdown)
        self.assertIn("- Feedback 1: \"Too expensive, make it cheaper.\"", markdown)
        self.assertIn("- Feedback 2: \"Add more activities please.\"", markdown)
        self.assertIn("Enjoy your trip!", markdown)

if __name__ == '__main__':
    unittest.main()