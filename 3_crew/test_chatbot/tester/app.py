import gradio as gr
from chatbot import TravelPlanner

planner = TravelPlanner()


def travel_agent(message, history):
    """
    Handles conversation flow:
    1. First input → Expect: country, budget
    2. After itinerary generated → treat input as feedback
    3. If user says 'export' → return markdown
    """

    message_lower = message.lower()

    try:
        # EXPORT COMMAND
        if "export" in message_lower:
            markdown = planner.export_markdown()
            return markdown

        # IF ITINERARY NOT GENERATED YET → Expect country + budget
        if planner._current_itinerary is None:

            # Expect format like: France, 2500
            parts = message.split(",")

            if len(parts) != 2:
                return "Please provide input in this format:\n\nCountry, Budget\n\nExample:\nFrance, 2000"

            country = parts[0].strip()
            try:
                budget = float(parts[1].strip())
            except ValueError:
                return "Budget must be a number. Example:\nFrance, 2000"

            planner.set_trip_details(country, budget)
            itinerary = planner.generate_itinerary()

            return format_itinerary(itinerary)

        # OTHERWISE → Treat as feedback
        else:
            updated = planner.optimize_itinerary(message)
            return format_itinerary(updated)

    except Exception as e:
        return f"Error: {str(e)}"


def format_itinerary(itinerary):
    """
    Convert structured itinerary dict into readable chat text
    """
    output = []
    output.append(f"🌍 Travel Plan for {itinerary['country']}")
    output.append(f"💰 Budget: ${itinerary['budget']:,.2f}\n")

    for day in itinerary["days"]:
        output.append(f"📅 Day {day['day']}")
        output.append(f"• Morning: {day['morning']}")
        output.append(f"• Afternoon: {day['afternoon']}")
        output.append(f"• Evening: {day['evening']}")
        output.append(f"• Stay: {day['stay']}")
        output.append(f"• Food: {day['food']}\n")

    output.append("Type feedback to optimize the itinerary.")
    output.append("Type 'export' to download markdown version.")

    return "\n".join(output)


demo = gr.ChatInterface(
    fn=travel_agent,
    title="AI Travel Planner ✈️",
    description="Enter: Country, Budget\nExample: Japan, 2500"
)

if __name__ == "__main__":
    demo.launch()