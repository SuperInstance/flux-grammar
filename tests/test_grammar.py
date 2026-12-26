"""Tests for the FLUX assembly grammar.

`grammar.py` lives at the repository root and the package is not installed by
CI, so the repository root is put on sys.path explicitly.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from grammar import (  # noqa: E402
    InstructionNode,
    LabelNode,
    Lexer,
    OPCODES,
    Parser,
    SIGNATURES,
    TokenType,
    Validator,
)


def tokens_of(source, token_type):
    return [t for t in Lexer(source).tokens if t.type is token_type]


def parse(source):
    return Parser(Lexer(source).tokens).parse()


def instructions_of(source):
    return [n for n in parse(source).instructions if isinstance(n, InstructionNode)]


# -- lexer ---------------------------------------------------------------


def test_lexer_recognises_an_opcode():
    ops = tokens_of("HALT", TokenType.OPCODE)
    assert len(ops) == 1
    assert ops[0].value == "HALT"


def test_lexer_recognises_a_register():
    regs = tokens_of("MOVI R0, 42", TokenType.REGISTER)
    assert [t.value for t in regs] == ["R0"]


def test_lexer_recognises_a_negative_immediate():
    imms = tokens_of("MOVI R0, -5", TokenType.IMMEDIATE)
    assert [t.value for t in imms] == ["-5"]


def test_lexer_recognises_a_hex_immediate():
    imms = tokens_of("MOVI R0, 0xFF", TokenType.IMMEDIATE)
    assert [t.value for t in imms] == ["0xFF"]


def test_lexer_recognises_a_label_definition():
    labels = tokens_of("loop:", TokenType.LABEL_DEF)
    assert [t.value for t in labels] == ["loop:"]


def test_lexer_recognises_a_comment():
    comments = tokens_of("; this is a comment", TokenType.COMMENT)
    assert len(comments) == 1


def test_lexer_counts_lines_across_newlines():
    ops = tokens_of("MOVI R0, 10\nADD R0, R0, R1\nHALT", TokenType.OPCODE)
    assert [t.value for t in ops] == ["MOVI", "ADD", "HALT"]
    assert [t.line for t in ops] == [1, 2, 3]


def test_lexer_does_not_match_an_opcode_inside_an_identifier():
    """'POPCOUNT' must lex as an identifier, not as POP followed by junk."""
    refs = tokens_of("POPCOUNT", TokenType.LABEL_REF)
    assert [t.value for t in refs] == ["POPCOUNT"]
    assert tokens_of("POPCOUNT", TokenType.OPCODE) == []


def test_lexer_prefers_the_longest_opcode():
    ops = tokens_of("MOVI16 R0, 1", TokenType.OPCODE)
    assert [t.value for t in ops] == ["MOVI16"]


# -- parser --------------------------------------------------------------


def test_parser_parses_a_bare_opcode():
    instrs = instructions_of("HALT")
    assert len(instrs) == 1
    assert instrs[0].opcode == "HALT"
    assert instrs[0].operands == []


def test_parser_parses_register_and_immediate_operands():
    instr = instructions_of("MOVI R0, 42")[0]
    assert instr.operands == ["R0", "42"]
    assert instr.operand_types == ["reg", "imm"]


def test_parser_parses_three_operands():
    instr = instructions_of("ADD R2, R0, R1")[0]
    assert instr.operands == ["R2", "R0", "R1"]


def test_parser_records_labels():
    program = parse("loop: INC R0")
    assert "loop" in program.labels


def test_label_points_at_the_instruction_it_labels():
    """A label must resolve to the instruction that follows it."""
    program = parse("loop: INC R0\nHALT")
    index = program.labels["loop"]
    assert isinstance(program.instructions[index], InstructionNode)
    assert program.instructions[index].opcode == "INC"


def test_parser_keeps_the_label_node_in_the_instruction_list():
    program = parse("loop: INC R0")
    assert any(isinstance(node, LabelNode) for node in program.instructions)


def test_parser_parses_a_full_program():
    source = "MOVI R0, 10\nloop: DEC R0\nJNZ R0, -4\nHALT"
    instrs = instructions_of(source)
    assert [i.opcode for i in instrs] == ["MOVI", "DEC", "JNZ", "HALT"]


def test_parser_ignores_comments_and_blank_lines():
    instrs = instructions_of("; a comment\n\nHALT\n")
    assert [i.opcode for i in instrs] == ["HALT"]


# -- validator -----------------------------------------------------------


def test_validator_accepts_a_valid_program():
    assert Validator(parse("HALT")).validate() is True
    assert Validator(parse("ADD R2, R0, R1")).validate() is True
    assert Validator(parse("MOVI R0, 42")).validate() is True


def test_validator_rejects_a_wrong_operand_count():
    validator = Validator(parse("ADD R0"))
    assert validator.validate() is False
    assert "expects 3 operands" in validator.errors[0]


def test_validator_rejects_a_wrong_operand_type():
    validator = Validator(parse("MOVI 42, R0"))
    assert validator.validate() is False
    assert "expected reg" in validator.errors[0]


def test_validator_rejects_an_unknown_opcode():
    program = parse("HALT")
    program.instructions.append(
        InstructionNode(type="instruction", line=9, opcode="NOPE", operands=[], operand_types=[])
    )
    validator = Validator(program)
    assert validator.validate() is False
    assert "Unknown opcode" in validator.errors[0]


def test_every_opcode_has_a_signature():
    assert len(SIGNATURES) == len(OPCODES)
