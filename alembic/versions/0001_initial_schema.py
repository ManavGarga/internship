"""Initial British Auction RFQ schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-01 00:00:00+00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

rfq_status_enum = postgresql.ENUM(
    "UPCOMING", "ACTIVE", "CLOSED", "FORCE_CLOSED", name="rfq_status", create_type=False
)
trigger_type_enum = postgresql.ENUM(
    "BID_RECEIVED",
    "ANY_RANK_CHANGE",
    "L1_CHANGE",
    name="trigger_type_enum",
    create_type=False,
)
activity_event_enum = postgresql.ENUM(
    "BID_PLACED",
    "TIME_EXTENDED",
    "RANK_CHANGED",
    "AUCTION_CLOSED",
    "FORCE_CLOSED",
    name="activity_event_enum",
    create_type=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    postgresql.ENUM(
        "UPCOMING", "ACTIVE", "CLOSED", "FORCE_CLOSED", name="rfq_status"
    ).create(bind, checkfirst=True)
    postgresql.ENUM(
        "BID_RECEIVED", "ANY_RANK_CHANGE", "L1_CHANGE", name="trigger_type_enum"
    ).create(bind, checkfirst=True)
    postgresql.ENUM(
        "BID_PLACED",
        "TIME_EXTENDED",
        "RANK_CHANGED",
        "AUCTION_CLOSED",
        "FORCE_CLOSED",
        name="activity_event_enum",
    ).create(bind, checkfirst=True)

    op.create_table(
        "rfqs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("reference_id", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("bid_start_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("bid_close_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("original_close_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("forced_close_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("pickup_date", sa.Date(), nullable=False),
        sa.Column(
            "status",
            rfq_status_enum,
            server_default=sa.text("'UPCOMING'"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("reference_id"),
        sa.CheckConstraint(
            "original_close_time > bid_start_time",
            name="chk_rfq_start_before_orig_close",
        ),
        sa.CheckConstraint(
            "bid_close_time >= original_close_time",
            name="chk_rfq_close_not_shrunk",
        ),
        sa.CheckConstraint(
            "forced_close_time > original_close_time",
            name="chk_rfq_forced_gt_orig_close",
        ),
        sa.CheckConstraint(
            "forced_close_time >= bid_close_time",
            name="chk_rfq_forced_gte_close",
        ),
    )

    op.create_table(
        "auction_configs",
        sa.Column("rfq_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("trigger_window_minutes", sa.Integer(), nullable=False),
        sa.Column("extension_minutes", sa.Integer(), nullable=False),
        sa.Column("trigger_type", trigger_type_enum, nullable=False),
        sa.ForeignKeyConstraint(["rfq_id"], ["rfqs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("rfq_id"),
        sa.CheckConstraint(
            "trigger_window_minutes >= 0",
            name="chk_config_trigger_window_non_negative",
        ),
        sa.CheckConstraint(
            "extension_minutes >= 0",
            name="chk_config_extension_non_negative",
        ),
    )

    op.create_table(
        "suppliers",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "bids",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("rfq_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("supplier_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("freight", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("origin_charges", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column(
            "destination_charges", sa.Numeric(precision=12, scale=2), nullable=False
        ),
        sa.Column(
            "total_price",
            sa.Numeric(precision=12, scale=2),
            sa.Computed(
                "freight + origin_charges + destination_charges",
                persisted=True,
            ),
            nullable=False,
        ),
        sa.Column("transit_time_days", sa.Integer(), nullable=False),
        sa.Column("quote_validity_date", sa.Date(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["rfq_id"], ["rfqs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["supplier_id"], ["suppliers.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("freight >= 0", name="chk_bid_freight_non_negative"),
        sa.CheckConstraint("origin_charges >= 0", name="chk_bid_origin_non_negative"),
        sa.CheckConstraint(
            "destination_charges >= 0", name="chk_bid_destination_non_negative"
        ),
        sa.CheckConstraint(
            "freight + origin_charges + destination_charges > 0",
            name="chk_bid_total_positive",
        ),
        sa.CheckConstraint("transit_time_days > 0", name="chk_bid_transit_positive"),
    )
    op.create_index("idx_bids_rfq_total_price", "bids", ["rfq_id", "total_price"])
    op.create_index("idx_bids_rfq_created_at", "bids", ["rfq_id", "created_at"])
    op.create_index(
        "idx_bids_rfq_supplier_created",
        "bids",
        ["rfq_id", "supplier_id", sa.text("created_at DESC")],
    )

    op.create_table(
        "activity_logs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("rfq_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("event_type", activity_event_enum, nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("old_close_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("new_close_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["rfq_id"], ["rfqs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "idx_activity_logs_rfq_created", "activity_logs", ["rfq_id", "created_at"]
    )


def downgrade() -> None:
    op.drop_index("idx_activity_logs_rfq_created", table_name="activity_logs")
    op.drop_table("activity_logs")

    op.drop_index("idx_bids_rfq_supplier_created", table_name="bids")
    op.drop_index("idx_bids_rfq_created_at", table_name="bids")
    op.drop_index("idx_bids_rfq_total_price", table_name="bids")
    op.drop_table("bids")

    op.drop_table("suppliers")
    op.drop_table("auction_configs")
    op.drop_table("rfqs")

    bind = op.get_bind()
    postgresql.ENUM(name="activity_event_enum").drop(bind, checkfirst=True)
    postgresql.ENUM(name="trigger_type_enum").drop(bind, checkfirst=True)
    postgresql.ENUM(name="rfq_status").drop(bind, checkfirst=True)
