import unittest
from unittest.mock import patch, mock_open, call
import io
import sys
import copy

# Assuming chatbot.py is in the same directory
from chatbot import BudgetManager, Itinerary, ItineraryOptimizer, MarkdownConverter, TravelPlanner

# Helper to capture print output for testing console interactions
class Capturing(list):
    def __enter__(self):
        self._stdout = sys.stdout
        sys.stdout = self._stringio = io.StringIO()
        return self
    def __exit__(self, *args):
        self.extend(self._stringio.getvalue().splitlines())
        del self._stringio    # ensure free up memory
        sys.stdout = self._stdout

class TestBudgetManager(unittest.TestCase):
    def test_init_valid_budget(self):
        bm = BudgetManager(1000.0)
        self.assertEqual(bm.total_budget, 1000.0)
        self.assertEqual(bm._spent_budget, 0.0)

    def test_init_zero_budget(self):
        bm = BudgetManager(0.0)
        self.assertEqual(bm.total_budget, 0.0)
        self.assertEqual(bm._spent_budget, 0.0)

    def test_init_negative_budget_raises_error(self):
        with self.assertRaises(ValueError):
            BudgetManager(-100.0)

    def test_get_remaining_budget_initial(self):
        bm = BudgetManager(500.0)
        self.assertEqual(bm.get_remaining_budget(), 500.0)

    def test_get_remaining_budget_after_spending(self):
        bm = BudgetManager(500.0)
        bm.update_spent_budget(100.0)
        self.assertEqual(bm.get_remaining_budget(), 400.0)

    def test_update_spent_budget_add_cost(self):
        bm = BudgetManager(1000.0)
        bm.update_spent_budget(200.0)
        self.assertEqual(bm._spent_budget, 200.0)
        bm.update_spent_budget(50.0)
        self.assertEqual(bm._spent_budget, 250.0)

    def test_update_spent_budget_negative_cost(self):
        bm = BudgetManager(1000.0)
        bm.update_spent_budget(200.0)
        bm.update_spent_budget(-50.0) # Reduce spent
        self.assertEqual(bm._spent_budget, 150.0)

    def test_update_spent_budget_negative_cost_below_zero(self):
        bm = BudgetManager(100.0)
        bm.update_spent_budget(50.0)
        bm.update_spent_budget(-100.0) # Should not go below zero
        self.assertEqual(bm._spent_budget, 0.0)

    def test_can_afford_true(self):
        bm = BudgetManager(500.0)
        bm.update_spent_budget(200.0)
        self.assertTrue(bm.can_afford(200.0))

    def test_can_afford_exact(self):
        bm = BudgetManager(500.0)
        bm.update_spent_budget(200.0)
        self.assertTrue(bm.can_afford(300.0))

    def test_can_afford_false(self):
        bm = BudgetManager(500.0)
        bm.update_spent_budget(200.0)
        self.assertFalse(bm.can_afford(301.0))

    def test_can_afford_zero_cost(self):
        bm = BudgetManager(500.0)
        bm.update_spent_budget(200.0)
        self.assertTrue(bm.can_afford(0.0))

class TestItinerary(unittest.TestCase):
    def setUp(self):
        self.itinerary = Itinerary("France", 1000.0)

    def test_init(self):
        self.assertEqual(self.itinerary.country, "France")
        self.assertEqual(self.itinerary.budget, 1000.0)
        self.assertIsInstance(self.itinerary.components, dict)
        self.assertIn("stay", self.itinerary.components)
        self.assertEqual(self.itinerary.calculate_total_cost(), 0.0)

    def test_add_component_valid(self):
        self.itinerary.add_component("stay", {'name': 'Hotel A', 'cost': 300.0})
        self.itinerary.add_component("food", {'name': 'Dinner', 'cost': 50.0})
        self.assertEqual(len(self.itinerary.components["stay"]), 1)
        self.assertEqual(self.itinerary.components["stay"][0]['name'], 'Hotel A')
        self.assertEqual(self.itinerary.calculate_total_cost(), 350.0)

    def test_add_component_new_type(self):
        self.itinerary.add_component("activity", {'name': 'Hiking', 'cost': 75.0})
        self.assertEqual(len(self.itinerary.components["activity"]), 1)
        self.assertEqual(self.itinerary.calculate_total_cost(), 75.0)

    def test_add_component_missing_cost(self):
        with self.assertRaises(ValueError):
            self.itinerary.add_component("stay", {'name': 'Hotel B'})

    def test_remove_component_existing(self):
        self.itinerary.add_component("stay", {'name': 'Hotel A', 'cost': 300.0})
        self.itinerary.add_component("food", {'name': 'Dinner', 'cost': 50.0})
        removed = self.itinerary.remove_component("stay", "Hotel A")
        self.assertTrue(removed)
        self.assertEqual(len(self.itinerary.components["stay"]), 0)
        self.assertEqual(self.itinerary.calculate_total_cost(), 50.0)

    def test_remove_component_non_existent_name(self):
        self.itinerary.add_component("stay", {'name': 'Hotel A', 'cost': 300.0})
        removed = self.itinerary.remove_component("stay", "Hotel B")
        self.assertFalse(removed)
        self.assertEqual(len(self.itinerary.components["stay"]), 1)
        self.assertEqual(self.itinerary.calculate_total_cost(), 300.0)

    def test_remove_component_non_existent_type(self):
        removed = self.itinerary.remove_component("activity", "Hiking")
        self.assertFalse(removed)
        self.assertEqual(self.itinerary.calculate_total_cost(), 0.0)

    def test_update_component_existing_cost(self):
        self.itinerary.add_component("stay", {'name': 'Hotel A', 'cost': 300.0})
        updated = self.itinerary.update_component("stay", "Hotel A", {'cost': 350.0})
        self.assertTrue(updated)
        self.assertEqual(self.itinerary.components["stay"][0]['cost'], 350.0)
        self.assertEqual(self.itinerary.calculate_total_cost(), 350.0)

    def test_update_component_existing_add_detail(self):
        self.itinerary.add_component("stay", {'name': 'Hotel A', 'cost': 300.0})
        updated = self.itinerary.update_component("stay", "Hotel A", {'nights': 3})
        self.assertTrue(updated)
        self.assertEqual(self.itinerary.components["stay"][0]['nights'], 3)
        self.assertEqual(self.itinerary.calculate_total_cost(), 300.0)

    def test_update_component_non_existent_name(self):
        self.itinerary.add_component("stay", {'name': 'Hotel A', 'cost': 300.0})
        updated = self.itinerary.update_component("stay", "Hotel B", {'cost': 400.0})
        self.assertFalse(updated)
        self.assertEqual(self.itinerary.calculate_total_cost(), 300.0)

    def test_update_component_non_existent_type(self):
        updated = self.itinerary.update_component("activity", "Hiking", {'cost': 100.0})
        self.assertFalse(updated)
        self.assertEqual(self.itinerary.calculate_total_cost(), 0.0)

    def test_get_components_all(self):
        self.itinerary.add_component("stay", {'name': 'Hotel A', 'cost': 300.0})
        self.itinerary.add_component("food", {'name': 'Dinner', 'cost': 50.0})
        all_comps = self.itinerary.get_components()
        self.assertEqual(len(all_comps), 2)
        self.assertIn({'name': 'Hotel A', 'cost': 300.0}, all_comps)
        self.assertIn({'name': 'Dinner', 'cost': 50.0}, all_comps)

    def test_get_components_specific_type(self):
        self.itinerary.add_component("stay", {'name': 'Hotel A', 'cost': 300.0})
        self.itinerary.add_component("food", {'name': 'Dinner', 'cost': 50.0})
        stays = self.itinerary.get_components("stay")
        self.assertEqual(len(stays), 1)
        self.assertEqual(stays[0]['name'], 'Hotel A')

    def test_get_components_non_existent_type(self):
        self.itinerary.add_component("stay", {'name': 'Hotel A', 'cost': 300.0})
        activities = self.itinerary.get_components("activity")
        self.assertEqual(len(activities), 0)

    def test_recalculate_total_cost(self):
        self.itinerary.add_component("stay", {'name': 'Hotel A', 'cost': 300.0})
        self.itinerary.components["stay"].append({'name': 'Hotel B', 'cost': 200.0}) # Manually add without using add_component
        self.itinerary.recalculate_total_cost()
        self.assertEqual(self.itinerary.calculate_total_cost(), 500.0)

    def test_str_representation(self):
        self.itinerary.add_component("stay", {'name': 'Luxury Resort', 'cost': 600.0, 'nights': 2})
        self.itinerary.add_component("food", {'name': 'Fine Dining', 'cost': 150.0})
        self.itinerary.add_component("place", {'name': 'Eiffel Tower', 'cost': 0.0})
        
        expected_str_part_1 = "--- Itinerary for France ---\n"
        expected_str_part_2 = "Total Budget: $1000.00\n"
        expected_str_part_3 = "Estimated Total Cost: $750.00\n"
        expected_str_part_4 = "Remaining Budget: $250.00\n\n"
        
        expected_str_part_5 = "--- STAY ---\n- Luxury Resort: $600.00 (nights: 2)\n\n"
        expected_str_part_6 = "--- FOOD ---\n- Fine Dining: $150.00\n\n"
        expected_str_part_7 = "--- PLACE ---\n- Eiffel Tower: $0.00\n\n"
        expected_str_part_8 = "--------------------------------------\n"

        output = str(self.itinerary)
        self.assertIn(expected_str_part_1, output)
        self.assertIn(expected_str_part_2, output)
        self.assertIn(expected_str_part_3, output)
        self.assertIn(expected_str_part_4, output)
        self.assertIn(expected_str_part_5, output)
        self.assertIn(expected_str_part_6, output)
        self.assertIn(expected_str_part_7, output)
        self.assertIn(expected_str_part_8, output)
        self.assertEqual(output.count('\n'), 17) # Check number of lines for a rough structure check

    def test_to_dict_and_from_dict(self):
        self.itinerary.add_component("stay", {'name': 'Hotel C', 'cost': 400.0})
        self.itinerary.add_component("travel", {'name': 'Train', 'cost': 120.0})
        
        itinerary_dict = self.itinerary.to_dict()
        
        self.assertEqual(itinerary_dict['country'], "France")
        self.assertEqual(itinerary_dict['budget'], 1000.0)
        self.assertEqual(itinerary_dict['_total_cost'], 520.0)
        self.assertIn({'name': 'Hotel C', 'cost': 400.0}, itinerary_dict['components']['stay'])
        
        new_itinerary = Itinerary.from_dict(itinerary_dict)
        
        self.assertEqual(new_itinerary.country, "France")
        self.assertEqual(new_itinerary.budget, 1000.0)
        self.assertEqual(new_itinerary.calculate_total_cost(), 520.0)
        self.assertIn({'name': 'Hotel C', 'cost': 400.0}, new_itinerary.components['stay'])
        self.assertIn({'name': 'Train', 'cost': 120.0}, new_itinerary.components['travel'])


class TestItineraryOptimizer(unittest.TestCase):
    def setUp(self):
        self.initial_itinerary = Itinerary("Japan", 2000.0)
        self.initial_itinerary.add_component("stay", {'name': 'Tokyo Hotel', 'cost': 800.0, 'nights': 4})
        self.initial_itinerary.add_component("food", {'name': 'Sushi Dinner', 'cost': 60.0})
        self.initial_itinerary.add_component("travel", {'name': 'Bullet Train', 'cost': 150.0, 'type': 'rail'})
        self.initial_itinerary.add_component("place", {'name': 'Temple Visit', 'cost': 20.0})
        self.initial_itinerary.recalculate_total_cost()
        self.optimizer = ItineraryOptimizer()

    @patch('builtins.print')
    def test_optimize_reduce_hotel_cost(self, mock_print):
        optimized_itinerary = self.optimizer.optimize(self.initial_itinerary, "reduce hotel cost")
        
        original_stay = self.initial_itinerary.get_components("stay")[0]
        optimized_stay = optimized_itinerary.get_components("stay")[0]
        
        self.assertNotEqual(id(self.initial_itinerary), id(optimized_itinerary)) # Ensure deepcopy
        self.assertLess(optimized_stay['cost'], original_stay['cost'])
        self.assertAlmostEqual(optimized_stay['cost'], 800 * 0.8) # 20% reduction
        self.assertEqual(optimized_itinerary.calculate_total_cost(), self.initial_itinerary.calculate_total_cost() - (800 * 0.2))
        self.assertIn('note', optimized_stay)
        mock_print.assert_called() # Print statements should be called

    @patch('builtins.print')
    def test_optimize_add_sightseeing(self, mock_print):
        original_place_count = len(self.initial_itinerary.get_components("place"))
        optimized_itinerary = self.optimizer.optimize(self.initial_itinerary, "add more sightseeing")
        
        new_place_count = len(optimized_itinerary.get_components("place"))
        self.assertEqual(new_place_count, original_place_count + 2)
        self.assertEqual(optimized_itinerary.get_components("place")[-2]['name'], 'Local Market Exploration')
        self.assertEqual(optimized_itinerary.get_components("place")[-1]['name'], 'Scenic Park Walk')
        self.assertEqual(optimized_itinerary.get_components("place")[-1]['cost'], 0.0)
        mock_print.assert_called()

    @patch('builtins.print')
    def test_optimize_cheaper_travel(self, mock_print):
        original_travel = self.initial_itinerary.get_components("travel")[0]
        optimized_itinerary = self.optimizer.optimize(self.initial_itinerary, "cheaper travel")
        
        optimized_travel = optimized_itinerary.get_components("travel")[0]
        self.assertLess(optimized_travel['cost'], original_travel['cost'])
        self.assertAlmostEqual(optimized_travel['cost'], 150 * 0.7) # 30% reduction
        self.assertEqual(optimized_itinerary.calculate_total_cost(), self.initial_itinerary.calculate_total_cost() - (150 * 0.3))
        self.assertEqual(optimized_travel['type'], 'public transport') # Type changed from 'rail' in mock
        mock_print.assert_called()

    @patch('builtins.print')
    def test_optimize_reduce_food_cost(self, mock_print):
        original_food = self.initial_itinerary.get_components("food")[0]
        optimized_itinerary = self.optimizer.optimize(self.initial_itinerary, "reduce food cost")
        
        optimized_food = optimized_itinerary.get_components("food")[0]
        self.assertLess(optimized_food['cost'], original_food['cost'])
        self.assertAlmostEqual(optimized_food['cost'], 60 * 0.75) # 25% reduction
        self.assertEqual(optimized_itinerary.calculate_total_cost(), self.initial_itinerary.calculate_total_cost() - (60 * 0.25))
        mock_print.assert_called()

    @patch('builtins.print')
    def test_optimize_no_specific_action_but_over_budget(self, mock_print):
        # Create an itinerary that is over budget
        over_budget_itinerary = Itinerary("Mars", 100.0)
        over_budget_itinerary.add_component("other", {'name': 'Space Suit', 'cost': 150.0})
        over_budget_itinerary.add_component("food", {'name': 'Space Food', 'cost': 50.0})
        over_budget_itinerary.recalculate_total_cost() # Total 200, budget 100

        optimized_itinerary = self.optimizer.optimize(over_budget_itinerary, "make it cheaper")
        
        # Expect general 5% reduction on all components
        self.assertAlmostEqual(optimized_itinerary.get_components()[0]['cost'], 150 * 0.95)
        self.assertAlmostEqual(optimized_itinerary.get_components()[1]['cost'], 50 * 0.95)
        self.assertAlmostEqual(optimized_itinerary.calculate_total_cost(), 200 * 0.95)
        mock_print.assert_called()
        
        # Check if warning about being over budget is printed
        captured_output = [c[0][0] for c in mock_print.call_args_list if 'Warning: Itinerary is still over budget' in c[0][0]]
        self.assertTrue(any("Warning: Itinerary is still over budget" in line for line in captured_output))

    @patch('builtins.print')
    def test_optimize_no_suitable_component_for_specific_feedback(self, mock_print):
        # Create an itinerary with no 'stay' components
        no_stay_itinerary = Itinerary("Moon", 500.0)
        no_stay_itinerary.add_component("food", {'name': 'Space Ration', 'cost': 25.0})
        no_stay_itinerary.recalculate_total_cost()
        
        # Try to reduce hotel cost when there are no hotels
        optimized_itinerary = self.optimizer.optimize(no_stay_itinerary, "reduce hotel cost")
        
        self.assertEqual(optimized_itinerary.calculate_total_cost(), no_stay_itinerary.calculate_total_cost())
        self.assertTrue("No stays found to optimize" in mock_print.call_args_list[0][0][0])
        # Since no specific optimization was found and it's within budget, it should not trigger general reduction.
        self.assertFalse(any("Attempting general cost reduction" in c[0][0] for c in mock_print.call_args_list))


class TestMarkdownConverter(unittest.TestCase):
    def setUp(self):
        self.itinerary = Itinerary("Italy", 1500.0)
        self.itinerary.add_component("stay", {'name': 'Hotel Rome', 'cost': 400.0, 'nights': 3})
        self.itinerary.add_component("food", {'name': 'Pizza Night', 'cost': 30.0})
        self.itinerary.add_component("travel", {'name': 'Train Florence', 'cost': 80.0, 'mode': 'rail'})
        self.itinerary.recalculate_total_cost()
        self.converter = MarkdownConverter()

    def test_convert_basic_itinerary(self):
        markdown = self.converter.convert(self.itinerary)
        
        self.assertIn("# Travel Itinerary for Italy", markdown)
        self.assertIn("## Budget Overview", markdown)
        self.assertIn("- **Original Budget**: $1500.00", markdown)
        self.assertIn("- **Estimated Total Cost**: $510.00", markdown)
        self.assertIn("- **Remaining Budget**: $990.00", markdown)
        
        self.assertIn("## Stay", markdown)
        self.assertIn("- **Hotel Rome**: $400.00 (Nights: 3)", markdown)
        
        self.assertIn("## Food", markdown)
        self.assertIn("- **Pizza Night**: $30.00", markdown)
        
        self.assertIn("## Travel", markdown)
        self.assertIn("- **Train Florence**: $80.00 (Mode: rail)", markdown)
        
        self.assertIn("## Notes", markdown)
        self.assertNotIn("WARNING: This itinerary is over budget!", markdown)

    def test_convert_over_budget_itinerary(self):
        over_budget_itinerary = Itinerary("Germany", 200.0)
        over_budget_itinerary.add_component("stay", {'name': 'Luxury Hotel', 'cost': 300.0})
        over_budget_itinerary.recalculate_total_cost()
        
        markdown = self.converter.convert(over_budget_itinerary)
        
        self.assertIn("- **Original Budget**: $200.00", markdown)
        self.assertIn("- **Estimated Total Cost**: $300.00", markdown)
        self.assertIn("- **Remaining Budget**: $-100.00", markdown)
        self.assertIn("**WARNING: This itinerary is over budget!**", markdown)

    def test_convert_no_components(self):
        empty_itinerary = Itinerary("EmptyLand", 500.0)
        empty_itinerary.components = {
            "stay": [], "food": [], "travel": [], "place": [], "other": []
        }
        empty_itinerary.recalculate_total_cost()
        
        markdown = self.converter.convert(empty_itinerary)
        
        self.assertIn("# Travel Itinerary for EmptyLand", markdown)
        self.assertIn("- **Estimated Total Cost**: $0.00", markdown)
        self.assertNotIn("## Stay", markdown) # Should not have headings for empty sections

    @patch('builtins.open', new_callable=mock_open)
    @patch('builtins.print')
    def test_save_to_file_success(self, mock_print, mock_file_open):
        markdown_content = "Test Markdown Content"
        filename = "test_output.md"
        
        self.converter.save_to_file(markdown_content, filename)
        
        mock_file_open.assert_called_once_with(filename, 'w', encoding='utf-8')
        mock_file_open().write.assert_called_once_with(markdown_content)
        mock_print.assert_called_once_with(f"Itinerary saved successfully to '{filename}'")

    @patch('builtins.open', new_callable=mock_open)
    @patch('builtins.print')
    def test_save_to_file_io_error(self, mock_print, mock_file_open):
        markdown_content = "Test Markdown Content"
        filename = "bad_path/test_output.md"
        mock_file_open.side_effect = IOError("Permission denied")
        
        self.converter.save_to_file(markdown_content, filename)
        
        mock_file_open.assert_called_once_with(filename, 'w', encoding='utf-8')
        mock_print.assert_called_once_with(f"Error saving itinerary to file '{filename}': Permission denied")


class TestTravelPlanner(unittest.TestCase):
    def setUp(self):
        self.planner = TravelPlanner()

    @patch('builtins.input', side_effect=['France', '1500'])
    def test_get_user_initial_input_valid(self, mock_input):
        country, budget = self.planner._get_user_initial_input()
        self.assertEqual(country, 'France')
        self.assertEqual(budget, 1500.0)
        self.assertEqual(mock_input.call_count, 2)

    @patch('builtins.print')
    @patch('builtins.input', side_effect=['', 'Italy', 'abc', '-100', '2000'])
    def test_get_user_initial_input_invalid_retries(self, mock_input, mock_print):
        country, budget = self.planner._get_user_initial_input()
        self.assertEqual(country, 'Italy')
        self.assertEqual(budget, 2000.0)
        
        # Check that error messages were printed
        mock_print.assert_any_call("Country cannot be empty. Please enter a valid country.")
        mock_print.assert_any_call("Invalid budget. Please enter a numeric value.")
        mock_print.assert_any_call("Budget must be a positive number.")
        self.assertEqual(mock_input.call_count, 5) # 1 for country (empty), 1 for country (valid), 1 for budget (abc), 1 for budget (-100), 1 for budget (valid)

    @patch('builtins.print')
    def test_generate_initial_itinerary_basic_budget(self, mock_print):
        itinerary = self.planner._generate_initial_itinerary("Spain", 1000.0)
        self.assertIsInstance(itinerary, Itinerary)
        self.assertEqual(itinerary.country, "Spain")
        self.assertEqual(itinerary.budget, 1000.0)
        # Check basic components are added
        self.assertGreater(len(itinerary.get_components("stay")), 0)
        self.assertGreater(len(itinerary.get_components("food")), 0)
        self.assertGreater(itinerary.calculate_total_cost(), 0.0)
        mock_print.assert_called()

    @patch('builtins.print')
    def test_generate_initial_itinerary_high_budget(self, mock_print):
        itinerary = self.planner._generate_initial_itinerary("USA", 3500.0)
        # Check for conditional components
        self.assertTrue(any("Luxury Hotel Upgrade" in c.get('name', '') for c in itinerary.get_components("stay")))
        self.assertTrue(any("Fine Dining Experience" in c.get('name', '') for c in itinerary.get_components("food")))
        self.assertTrue(any("Day Trip Excursion" in c.get('name', '') for c in itinerary.get_components("travel")))
        self.assertTrue(any("Adventure Activity" in c.get('name', '') for c in itinerary.get_components("place")))
        mock_print.assert_called()


    @patch('builtins.print')
    def test_present_itinerary(self, mock_print):
        test_itinerary = Itinerary("Portugal", 800.0)
        test_itinerary.add_component("stay", {'name': 'Hostel', 'cost': 200.0})
        test_itinerary.recalculate_total_cost()
        
        self.planner._present_itinerary(test_itinerary)
        
        # Verify specific content is printed
        mock_print.assert_any_call("YOUR CURRENT TRAVEL ITINERARY".center(50))
        mock_print.assert_any_call(str(test_itinerary)) # Checks if __str__ of Itinerary is used
        mock_print.assert_any_call("Total Estimated Cost: $200.00")
        mock_print.assert_any_call("Your Initial Budget:  $800.00")
        mock_print.assert_any_call("Remaining Budget:     $600.00")

    @patch('builtins.print')
    def test_present_itinerary_over_budget(self, mock_print):
        test_itinerary = Itinerary("Portugal", 100.0)
        test_itinerary.add_component("stay", {'name': 'Hostel', 'cost': 200.0})
        test_itinerary.recalculate_total_cost()
        
        self.planner._present_itinerary(test_itinerary)
        
        mock_print.assert_any_call("*** WARNING: You are OVER BUDGET by $100.00! ***")

    @patch('builtins.input', side_effect=['yes'])
    def test_get_user_satisfaction_yes(self, mock_input):
        self.assertTrue(self.planner._get_user_satisfaction())
        self.assertEqual(mock_input.call_count, 1)

    @patch('builtins.input', side_effect=['n'])
    def test_get_user_satisfaction_no(self, mock_input):
        self.assertFalse(self.planner._get_user_satisfaction())
        self.assertEqual(mock_input.call_count, 1)

    @patch('builtins.print')
    @patch('builtins.input', side_effect=['maybe', 'yes'])
    def test_get_user_satisfaction_invalid_then_valid(self, mock_input, mock_print):
        self.assertTrue(self.planner._get_user_satisfaction())
        mock_print.assert_called_once_with("Invalid input. Please type 'yes' or 'no'.")
        self.assertEqual(mock_input.call_count, 2)

    @patch('builtins.input', side_effect=['reduce hotel cost'])
    def test_get_optimization_feedback_valid(self, mock_input):
        feedback = self.planner._get_optimization_feedback()
        self.assertEqual(feedback, "reduce hotel cost")
        self.assertEqual(mock_input.call_count, 1)

    @patch('builtins.print')
    @patch('builtins.input', side_effect=['', 'add more sightseeing'])
    def test_get_optimization_feedback_empty_then_valid(self, mock_input, mock_print):
        feedback = self.planner._get_optimization_feedback()
        self.assertEqual(feedback, "add more sightseeing")
        mock_print.assert_called_once_with("Feedback cannot be empty. Please tell me what you'd like to change.")
        self.assertEqual(mock_input.call_count, 2)

    @patch('chatbot.ItineraryOptimizer.optimize', return_value=Itinerary("Optimized", 100.0))
    def test_optimize_itinerary(self, mock_optimize):
        initial_itinerary = Itinerary("Original", 200.0)
        feedback = "make it better"
        optimized_itinerary = self.planner._optimize_itinerary(initial_itinerary, feedback)
        
        mock_optimize.assert_called_once_with(initial_itinerary, feedback)
        self.assertEqual(optimized_itinerary.country, "Optimized")

    @patch('chatbot.MarkdownConverter')
    @patch.object(TravelPlanner, '_present_itinerary')
    @patch('builtins.print')
    def test_confirm_and_save(self, mock_print, mock_present, MockMarkdownConverter):
        # Create a mock MarkdownConverter instance
        mock_converter_instance = MockMarkdownConverter.return_value
        mock_converter_instance.convert.return_value = "Mock Markdown Content"
        
        test_itinerary = Itinerary("Chile", 500.0)
        test_itinerary.add_component("place", {'name': 'Santiago', 'cost': 100.0})
        test_itinerary.recalculate_total_cost()

        self.planner._confirm_and_save(test_itinerary)
        
        mock_present.assert_called_once_with(test_itinerary)
        MockMarkdownConverter.assert_called_once() # Ensures converter is instantiated
        mock_converter_instance.convert.assert_called_once_with(test_itinerary)
        mock_converter_instance.save_to_file.assert_called_once_with("Mock Markdown Content", "chile_travel_itinerary.md")
        mock_print.assert_any_call("Your final itinerary is ready to be saved.")
        mock_print.assert_any_call("Your full itinerary has been saved as 'chile_travel_itinerary.md'.")

    @patch('chatbot.TravelPlanner._get_user_initial_input', return_value=("Norway", 1000.0))
    @patch('chatbot.TravelPlanner._generate_initial_itinerary')
    @patch('chatbot.TravelPlanner._present_itinerary')
    @patch('chatbot.TravelPlanner._get_user_satisfaction', side_effect=[False, True]) # Not satisfied first, then satisfied
    @patch('chatbot.TravelPlanner._get_optimization_feedback', return_value="reduce hotel cost")
    @patch('chatbot.TravelPlanner._optimize_itinerary')
    @patch('chatbot.TravelPlanner._confirm_and_save')
    @patch('builtins.print')
    def test_run_full_flow(self, mock_print, mock_confirm_and_save, mock_optimize, 
                           mock_get_feedback, mock_get_satisfaction, mock_present, 
                           mock_generate_itinerary, mock_get_initial_input):
        
        # Set up mock return values for initial itinerary generation and optimization
        initial_itinerary_mock = Itinerary("Norway", 1000.0)
        initial_itinerary_mock.add_component("stay", {'name': 'Basic Hotel', 'cost': 500.0})
        initial_itinerary_mock.recalculate_total_cost()
        mock_generate_itinerary.return_value = initial_itinerary_mock

        optimized_itinerary_mock = Itinerary("Norway", 1000.0)
        optimized_itinerary_mock.add_component("stay", {'name': 'Cheaper Hotel', 'cost': 400.0})
        optimized_itinerary_mock.recalculate_total_cost()
        mock_optimize.return_value = optimized_itinerary_mock

        self.planner.run()

        mock_get_initial_input.assert_called_once()
        mock_generate_itinerary.assert_called_once_with("Norway", 1000.0)
        
        self.assertEqual(mock_present.call_count, 2) # Initial + After optimization
        mock_get_satisfaction.assert_called_once_with() # Only called once at the start of loop iteration
        mock_get_feedback.assert_called_once()
        mock_optimize.assert_called_once_with(initial_itinerary_mock, "reduce hotel cost")
        mock_confirm_and_save.assert_called_once_with(optimized_itinerary_mock)
        
        # Check initial and final print statements
        mock_print.assert_any_call("Welcome to the Interactive Travel Itinerary Planner!")
        mock_print.assert_any_call("Thank you for using the Travel Itinerary Planner! Happy travels!")
        mock_print.assert_any_call("\nPresenting optimized itinerary...")


if __name__ == '__main__':
    unittest.main()