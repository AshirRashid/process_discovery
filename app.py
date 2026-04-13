import gradio as gr
from generate import reconstruct
from query import DEFAULT_QUERY

_PLACEHOLDER = "_Waiting for query..._"


def search(q: str, source: str) -> tuple[str, str]:
    if not q.strip():
        return "Enter a query above.", ""
    try:
        documents, narrative = reconstruct(q, source.lower())
    except Exception as e:
        return "", f"**Error:** {e}"

    cards = []
    for i, d in enumerate(documents, 1):
        cards.append(
            f"### [{i}] {d['subject']}  \n"
            f"**From:** {d['sender']}  \n"
            f"**Date:** {d['date']}  \n"
            f"**Score:** {d['score']}  \n\n"
            f"{d['snippet']}..."
        )
    docs_md = "\n\n---\n\n".join(cards) if cards else "No results found."
    narrative_md = narrative if narrative else ""

    return docs_md, narrative_md


with gr.Blocks(title="Email Process Finder") as app:
    gr.Markdown("# Email Process Finder")

    with gr.Row():
        query_box = gr.Textbox(label="Query", value=DEFAULT_QUERY, lines=2, scale=4)
        source_selector = gr.Radio(
            choices=["Gmail", "WhatsApp"],
            value="Gmail",
            label="Source",
            scale=1,
        )

    search_btn = gr.Button("Search", variant="primary")

    with gr.Row():
        with gr.Column():
            gr.Markdown("## Retrieved Documents")
            docs_out = gr.Markdown(value=_PLACEHOLDER)
        with gr.Column():
            gr.Markdown("## Process Discovery")
            narrative_out = gr.Markdown(value=_PLACEHOLDER)

    search_btn.click(
        fn=lambda q, s: ("_Searching..._", "_Generating narrative..._"),
        inputs=[query_box, source_selector],
        outputs=[docs_out, narrative_out],
        queue=False,
    ).then(
        fn=search,
        inputs=[query_box, source_selector],
        outputs=[docs_out, narrative_out],
    )

app.launch()
