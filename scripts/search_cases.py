"""Public benchmark inputs. The prover never imports this module."""

COMBINATIONS = [
    ("nested", "S1", "(p & (q & r)) strictif r"),
    ("diamond", "S2", "<>((p & q) & r) strictif <>q"),
    ("twice", "S3", "(p strictif q) strictif (<><>p strictif <><>q)"),
    ("collapse", "S4", "<><>((p & q) & r) strictif <>p"),
    ("primary", "PRIMARY", "<><>((p & q) & r) strictif ~<>~<>p"),
    ("alternative", "ALT", "<><>((p & q) & r) strictif ~<>~<>p"),
]

ORDINARY = [
    ("identity", "S1", "p strictif p"),
    ("renamed", "S1", "(u | v) strictif (u | v)"),
    ("projection", "S1", "(p & q) strictif p"),
    ("A7", "S1", "~<>p strictif ~p"),
    ("fold", "S4", "<><><>p <=> <>p"),
    ("C11", "ALT", "<>p strictif ~<>~<>p"),
]

CONTROLS = [("arrow", "S1", "p strictif q"), ("atom", "S1", "p"), ("neg", "S1", "~p")]
