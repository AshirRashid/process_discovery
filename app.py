import gradio as gr
from generate import reconstruct
from query import DEFAULT_QUERY


def search(q: str) -> tuple[str, str]:
    emails, narrative = reconstruct(q)

    email_cards = []
    for i, e in enumerate(emails, 1):
        email_cards.append(
            f"**[{i}] {e['subject']}**  \n"
            f"{e['sender']} · {e['date']} · score {e['score']}  \n"
            f"{e['snippet']}..."
        )
    emails_md = "\n\n---\n\n".join(email_cards) if email_cards else "No results found."

    return emails_md, narrative


with gr.Blocks(title="Email Process Finder") as app:
    gr.Markdown("# Email Process Finder")
    gr.Markdown("Describe a process or workflow — the system will retrieve relevant emails and reconstruct what the process looks like.")

    with gr.Row():
        query_box = gr.Textbox(label="Query", placeholder=DEFAULT_QUERY, lines=2, scale=4)
        search_btn = gr.Button("Search", variant="primary", scale=1)

    with gr.Row():
        emails_out = gr.Markdown(label="Retrieved Emails")
        narrative_out = gr.Markdown(label="Process Narrative")

    search_btn.click(fn=search, inputs=query_box, outputs=[emails_out, narrative_out])

app.launch()
