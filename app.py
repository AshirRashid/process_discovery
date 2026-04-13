import gradio as gr
from generate import reconstruct
from query import DEFAULT_QUERY


def search(q: str) -> tuple[str, str]:
    if not q.strip():
        return "Enter a query above.", ""
    try:
        emails, narrative = reconstruct(q)
    except Exception as e:
        return "", f"Error: {e}"

    email_cards = []
    for i, e in enumerate(emails, 1):
        email_cards.append(
            f"[{i}] {e['subject']}\n"
            f"{e['sender']} · {e['date']} · score {e['score']}\n"
            f"{e['snippet']}...\n"
        )
    emails_text = "\n---\n".join(email_cards) if email_cards else "No results found."

    return emails_text, narrative


with gr.Blocks(title="Email Process Finder") as app:
    gr.Markdown("# Email Process Finder")

    query_box = gr.Textbox(label="Query", placeholder=DEFAULT_QUERY, lines=2)
    search_btn = gr.Button("Search", variant="primary")

    with gr.Row():
        emails_out = gr.Textbox(label="Retrieved Emails", lines=20, interactive=False)
        narrative_out = gr.Textbox(label="Process Narrative", lines=20, interactive=False)

    search_btn.click(fn=search, inputs=query_box, outputs=[emails_out, narrative_out])

app.launch()
