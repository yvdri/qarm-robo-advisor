"""Tests of the chart of the holdings (ui.weights_chart): each bar shows what stays, what the views add and what they remove."""

import numpy as np
import pandas as pd

import ui


def table():
    return pd.DataFrame({"Class": ["Cash", "Equity", "Equity", "Alternatives"],
                         "SAA": [18.0, 24.0, 5.0, 4.0], "With views": [18.0, 32.5, 3.0, 0.0]},
                        index=["Cash", "US Large Cap Equity", "Japan Equity", "Gold"])


def bars(fig):
    """x values of each bar trace, without the gap rows, by name of the trace."""
    return {trace.name: [x for label, x in zip(trace.y, trace.x) if label.strip()] for trace in fig.data}


def test_a_bar_is_what_stays_plus_what_is_added_or_removed():
    """What stays and what is added make the weight with views; what stays and what is removed make the weight of the SAA."""
    data = bars(ui.weights_chart(table()))
    kept, added, removed = (np.array(data[name]) for name in ["Weight kept", "Added by your views", "Removed by your views"])
    assert np.allclose(kept + added, [18.0, 32.5, 3.0, 0.0])
    assert np.allclose(kept + removed, [18.0, 24.0, 5.0, 4.0])
    assert np.allclose(added, [0, 8.5, 0, 0]) and np.allclose(removed, [0, 0, 2.0, 4.0])


def test_without_views_there_is_only_the_weight_that_stays():
    same = table().assign(**{"With views": table()["SAA"]})
    fig = ui.weights_chart(same)
    assert [trace.name for trace in fig.data] == ["Weight kept"] and not fig.layout.showlegend


def test_a_weight_of_minus_zero_is_shown_as_zero():
    """The solver can leave a weight of -0.0000001: the chart shows 0.0%, never -0.0%."""
    fig = ui.weights_chart(table().assign(**{"With views": [18.0, 32.5, 3.0, -1e-9]}))
    notes = [annotation.text for annotation in fig.layout.annotations]
    assert "<b>0.0%</b>" in notes[3] and "-0.0%" not in notes[3]
    assert min(min(trace.x) for trace in fig.data) >= 0


def test_the_legend_lists_what_stays_first():
    assert [trace.name for trace in ui.weights_chart(table()).data] == ["Weight kept", "Added by your views", "Removed by your views"]
    assert ui.weights_chart(table()).layout.legend.traceorder == "normal"


def test_each_class_is_separated_by_a_gap_and_each_row_is_named():
    fig = ui.weights_chart(table())
    labels = list(fig.data[0].y)
    assert len(labels) == len(set(labels)) == 4 + 2                          # four rows, a gap before Equity and a gap before Alternatives
    assert [label.strip() == "" for label in labels] == [False, True, False, False, True, False]
    assert any("US Large Cap Equity" in label for label in labels)
    notes = [annotation.text for annotation in fig.layout.annotations]
    assert len(notes) == 4 and "+8.5" in notes[1] and "-2.0" in notes[2] and "-4.0" in notes[3] and "+" not in notes[0]
