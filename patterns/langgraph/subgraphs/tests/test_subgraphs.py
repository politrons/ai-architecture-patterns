"""Check which fields cross the subgraph boundary."""

from unittest.mock import patch

from ollama import GenerateResponse

from subgraphs import build_graph


def test_child_passes_only_shared_fields_to_parent():
    # Test double: the second call must summarize the first call's translation.
    with patch("subgraphs.ollama.generate") as generate:
        generate.side_effect = [
            GenerateResponse(response="La biblioteca cierra hoy a las 17:00."),
            GenerateResponse(response="Cierre a las 17:00."),
        ]
        result = build_graph().invoke({"notice": "The library closes today at 17:00."})

    assert (
        generate.call_args_list[1].kwargs["prompt"]
        == "La biblioteca cierra hoy a las 17:00."
    )
    assert result["bulletin"] == "Biblioteca | Cierre a las 17:00."
    assert "spanish" not in result
