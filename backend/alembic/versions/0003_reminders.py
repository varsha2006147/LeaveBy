"""reminders: user settings, push subscriptions, check-ins

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-07 16:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0003'
down_revision: Union[str, Sequence[str], None] = '0002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # server_default so existing users get sensible settings without a data migration
    op.add_column('users', sa.Column('checkin_time', sa.Time(), nullable=False, server_default='21:00:00'))
    op.add_column('users', sa.Column('remind_minutes', sa.Integer(), nullable=False, server_default='10'))

    op.create_table('push_subscriptions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('endpoint', sa.String(length=500), nullable=False),
    sa.Column('p256dh', sa.String(length=200), nullable=False),
    sa.Column('auth', sa.String(length=100), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('endpoint')
    )
    op.create_index(op.f('ix_push_subscriptions_user_id'), 'push_subscriptions', ['user_id'], unique=False)

    op.create_table('checkins',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('routine_id', sa.Integer(), nullable=False),
    sa.Column('day', sa.Date(), nullable=False),
    sa.Column('status', sa.String(length=10), nullable=False),
    sa.Column('departure_time', sa.Time(), nullable=True),
    sa.Column('planned_leave_by', sa.Time(), nullable=True),
    sa.Column('checkin_sent_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('morning_sent_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('checkin_token_hash', sa.String(length=64), nullable=True),
    sa.Column('book_token_hash', sa.String(length=64), nullable=True),
    sa.Column('book_quote_id', sa.Integer(), nullable=True),
    sa.ForeignKeyConstraint(['book_quote_id'], ['quotes.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['routine_id'], ['routines.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('routine_id', 'day', name='uq_checkin_routine_day')
    )


def downgrade() -> None:
    op.drop_table('checkins')
    op.drop_index(op.f('ix_push_subscriptions_user_id'), table_name='push_subscriptions')
    op.drop_table('push_subscriptions')
    op.drop_column('users', 'remind_minutes')
    op.drop_column('users', 'checkin_time')
