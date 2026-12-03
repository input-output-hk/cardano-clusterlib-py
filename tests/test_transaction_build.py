"""Tests for transaction build output handling."""

import pathlib as pl
from types import SimpleNamespace
from unittest import mock

import pytest

from cardano_clusterlib import consts
from cardano_clusterlib import structs
from cardano_clusterlib import transaction_group


@pytest.mark.parametrize(
    ("stdout", "stderr", "cost_only", "expected_fee", "expects_view"),
    [
        pytest.param(
            b"",
            b"Estimated transaction fee: 180000 Lovelace\nWarning: deprecated option\n",
            True,
            180_000,
            False,
            id="stderr-with-warning",
        ),
        pytest.param(
            b"Estimated transaction fee: 180000 Lovelace\n", b"", True, 180_000, False, id="stdout"
        ),
        pytest.param(
            b"Estimated transaction fee: Coin 180000\n",
            b"",
            False,
            180_000,
            False,
            id="legacy-coin",
        ),
        pytest.param(b"", b"", True, -1, False, id="cost-only-without-fee"),
        pytest.param(b"", b"", False, 180_000, True, id="body-without-fee"),
    ],
)
def test_build_fee(
    tmp_path: pl.Path,
    stdout: bytes,
    stderr: bytes,
    cost_only: bool,
    expected_fee: int,
    expects_view: bool,
) -> None:
    """Read the estimated fee without treating script-cost output as a transaction body."""
    cluster = SimpleNamespace(
        cli=mock.Mock(return_value=structs.CLIOut(stdout=stdout, stderr=stderr)),
        era_in_use="conway",
        era_in_use_value=consts.Eras.CONWAY.value,
        genesis={"protocolParams": {"minFeeB": 155381}},
        magic_args=[],
        overwrite_outfiles=True,
        socket_args=[],
    )
    tx_group = transaction_group.TransactionGroup(cluster)
    txin = structs.UTXOData(utxo_hash="a" * 64, utxo_ix=0, amount=10_000_000, address="source")
    cost_file = tmp_path / "test.cost" if cost_only else None
    with mock.patch.object(
        tx_group, "view_tx_dict", return_value={"fee": "180000 Lovelace"}
    ) as view_tx:
        output = tx_group.build_tx(
            src_address="source",
            tx_name="test",
            txins=[txin],
            txouts=[structs.TxOut(address="destination", amount=8_000_000)],
            deposit=0,
            calc_script_cost_file=cost_file,
            destination_dir=tmp_path,
        )

    assert output.fee == expected_fee
    if expects_view:
        view_tx.assert_called_once_with(tx_body_file=tmp_path / "test_tx.body")
    else:
        view_tx.assert_not_called()
