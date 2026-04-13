import gradio as gr
from generate import reconstruct
from ner import anonymise_all
from query import DEFAULT_QUERY

_PLACEHOLDER = "_Waiting for query..._"


def search(q: str, source: str) -> tuple[str, str]:
    if not q.strip():
        return "Enter a query above.", ""
    try:
        documents, narrative = reconstruct(q, source.lower())
    except Exception as e:
        return "", f"**Error:** {e}"

    # Collect every displayed text field into one batch so the entity map
    # is consistent across snippets, senders, dates, subjects and the narrative
    n = len(documents)
    snippets  = [d["snippet"] for d in documents]
    senders   = [d["sender"]  for d in documents]
    dates     = [d["date"]    for d in documents]
    subjects  = [d["subject"] for d in documents]

    batch = snippets + senders + dates + subjects + [narrative]
    anonymised = anonymise_all(batch)

    anon_snippets  = anonymised[0:n]
    anon_senders   = anonymised[n:2*n]
    anon_dates     = anonymised[2*n:3*n]
    anon_subjects  = anonymised[3*n:4*n]
    anon_narrative = anonymised[-1]

    cards = []
    for i, d in enumerate(documents):
        cards.append(
            f"### [{i+1}] {anon_subjects[i]}  \n"
            f"**From:** {anon_senders[i]}  \n"
            f"**Date:** {anon_dates[i]}  \n"
            f"**Score:** {d['score']}  \n\n"
            f"{anon_snippets[i]}..."
        )
    docs_md = "\n\n---\n\n".join(cards) if cards else "No results found."
    narrative_md = anon_narrative if anon_narrative else ""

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
