import gradio as gr
from generate import reconstruct
from ner import anonymise_all

_PLACEHOLDER = "_Waiting for topic..._"


def search(topic: str, source: str) -> tuple[str, str]:
    if not topic.strip():
        return "_Enter a topic above._", ""
    try:
        documents, narrative = reconstruct(topic, source.lower())
    except Exception as e:
        return "", f"**Error:** {e}"

    # Anonymise all displayed fields together for consistent entity labelling
    n = len(documents)
    snippets = [d["snippet"] for d in documents]
    senders  = [d["sender"]  for d in documents]
    dates    = [d["date"]    for d in documents]
    subjects = [d["subject"] for d in documents]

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
    evidence_md = "\n\n---\n\n".join(cards) if cards else "No documents found."

    return anon_narrative, evidence_md


with gr.Blocks(title="Process Discovery") as app:
    gr.Markdown("# Process Discovery")
    gr.Markdown("Describe a topic or domain — the system will discover the underlying process from your communications.")

    with gr.Row():
        topic_box = gr.Textbox(
            label="Topic",
            placeholder="e.g. meeting scheduling, expense approvals, project handoffs",
            lines=2,
            scale=4,
        )
        source_selector = gr.Radio(
            choices=["Gmail", "WhatsApp"],
            value="Gmail",
            label="Source",
            scale=1,
        )

    search_btn = gr.Button("Discover Process", variant="primary")

    gr.Markdown("## Process Narrative")
    narrative_out = gr.Markdown(value=_PLACEHOLDER)

    with gr.Accordion(label="Evidence (retrieved documents)", open=False):
        evidence_out = gr.Markdown(value=_PLACEHOLDER)

    search_btn.click(
        fn=lambda t, s: ("_Analysing..._", "_Retrieving evidence..._"),
        inputs=[topic_box, source_selector],
        outputs=[narrative_out, evidence_out],
        queue=False,
    ).then(
        fn=search,
        inputs=[topic_box, source_selector],
        outputs=[narrative_out, evidence_out],
    )

app.launch()
