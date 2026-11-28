# main.py

import uuid
import os  # Import os module for file operations
from customer_support_chat.app.graph import multi_agentic_graph
from customer_support_chat.app.core.logger import logger

from customer_support_chat.app.services.guardrails.check import check_guardrails
from customer_support_chat.app.services.guardrails.context import rewrite_query_with_context


def main():
    # Generate and save the graph visualization
    try:
        # Generate the graph object with xray=True to include node details
        graph = multi_agentic_graph.get_graph(xray=True)
        # Draw the graph as a PNG image using Mermaid
        graph_image = graph.draw_mermaid_png()
        graphs_dir = "./graphs"
        if not os.path.exists(graphs_dir):
            os.makedirs(graphs_dir)
        image_path = os.path.join(graphs_dir, "multi-agent-rag-system-graph.png")
        with open(image_path, "wb") as f:
            f.write(graph_image)
        print(f"Graph saved at {image_path}")
    except Exception as e:
        logger.error(f"An error occurred while generating the graph visualization: {e}")
        print("Graph visualization could not be generated. Continuing without it.")

    # Generate a unique thread ID for the session
    thread_id = str(uuid.uuid4())

    config = {"configurable": {"thread_id": thread_id}}

    # Variable to track printed message IDs to avoid duplicates
    printed_message_ids = set()

    try:
        while True:
            user_input = input("User: ")
            if user_input.strip().lower() in ["quit", "exit", "q"]:
                print("Goodbye!")
                break

            # Get current state for context extraction
            snapshot = multi_agentic_graph.get_state(config)
            messages = snapshot.values.get("messages", []) if snapshot.values else []

            # Rewrite query with recent context for追问 handling
            rewritten_input = rewrite_query_with_context(user_input, messages)

            # Pre-filter: Check guardrails BEFORE entering the graph
            is_safe, rejection_message, intent = check_guardrails(rewritten_input)
            if not is_safe:
                # Print rejection message directly, don't enter the graph
                print(f"\n{rejection_message}\n")
                continue

            # Process the user input through the graph (use invoke instead of stream)
            result = multi_agentic_graph.invoke(
                {"messages": [("user", user_input)], "intent": intent}, config
            )

            # Display all messages from the result
            messages = result.get("messages", [])
            for message in messages:
                if message.id not in printed_message_ids:
                    message.pretty_print()
                    printed_message_ids.add(message.id)

    except Exception as e:
        logger.error(f"An error occurred: {e}")
        print("An unexpected error occurred. Please check the logs for more details.")

if __name__ == "__main__":
    main()
