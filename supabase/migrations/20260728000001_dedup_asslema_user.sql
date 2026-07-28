-- Dedup duplicate asslema@m3llm.cafe users blocking OpenWebUI v0.11.0 migration
-- f0bd01a18a3d_add_unique_normalized_user_email_index.py requires no duplicate emails.
--
-- OpenWebUI v0.11.0 has ZERO ForeignKey constraints pointing to the `user` table.
-- All user_id columns are plain strings — no CASCADE, no FK to fail loudly.
-- We must enumerate every user_id-bearing table explicitly and reassign before delete.
--
-- Strategy:
--   1. Find the two asslema@m3llm.cafe user ids.
--   2. Pick keeper = user with more chats (tiebreak: older created_at).
--   3. For join/member tables with potential unique constraints (group_member,
--      channel_member, pinned_note): DELETE duplicate's rows where keeper already
--      has a matching parent row, then UPDATE the rest.
--   4. For all other tables: UPDATE user_id = keeper WHERE user_id = duplicate.
--   5. DELETE the duplicate auth row + user row.
-- Idempotent: no-ops if no duplicate exists.

DO $$
DECLARE
    keeper_id   TEXT;
    dup_id      TEXT;
    keeper_chats  INT;
    dup_chats     INT;
    dup_count   INT;
BEGIN
    -- Check if a duplicate exists
    SELECT COUNT(*) INTO dup_count
    FROM "user"
    WHERE lower(email) = lower('asslema@m3llm.cafe');

    IF dup_count <= 1 THEN
        RAISE NOTICE 'No duplicate asslema@m3llm.cafe found — skipping dedup.';
        RETURN;
    END IF;

    -- Identify the two users, pick keeper = more chats (tiebreak: older created_at)
    SELECT id INTO keeper_id
    FROM "user"
    WHERE lower(email) = lower('asslema@m3llm.cafe')
    ORDER BY (
        SELECT COUNT(*) FROM chat WHERE chat.user_id = "user".id
    ) DESC, created_at ASC
    LIMIT 1;

    SELECT id INTO dup_id
    FROM "user"
    WHERE lower(email) = lower('asslema@m3llm.cafe')
    AND id <> keeper_id
    ORDER BY created_at ASC
    LIMIT 1;

    SELECT COUNT(*) INTO keeper_chats FROM chat WHERE chat.user_id = keeper_id;
    SELECT COUNT(*) INTO dup_chats    FROM chat WHERE chat.user_id = dup_id;

    RAISE NOTICE 'Keeper: % (% chats), Duplicate: % (% chats)', keeper_id, keeper_chats, dup_id, dup_chats;

    -- Member/join tables with potential unique(parent_id, user_id): dedup first
    -- group_member(group_id, user_id)
    DELETE FROM group_member
    WHERE user_id = dup_id
      AND group_id IN (SELECT group_id FROM group_member WHERE user_id = keeper_id);
    UPDATE group_member SET user_id = keeper_id WHERE user_id = dup_id;

    -- channel_member(channel_id, user_id)
    DELETE FROM channel_member
    WHERE user_id = dup_id
      AND channel_id IN (SELECT channel_id FROM channel_member WHERE user_id = keeper_id);
    UPDATE channel_member SET user_id = keeper_id WHERE user_id = dup_id;

    -- pinned_note(user_id, note_id)
    DELETE FROM pinned_note
    WHERE user_id = dup_id
      AND note_id IN (SELECT note_id FROM pinned_note WHERE user_id = keeper_id);
    UPDATE pinned_note SET user_id = keeper_id WHERE user_id = dup_id;

    -- message_reaction(message_id, user_id) — potential unique
    DELETE FROM message_reaction
    WHERE user_id = dup_id
      AND message_id IN (SELECT message_id FROM message_reaction WHERE user_id = keeper_id);
    UPDATE message_reaction SET user_id = keeper_id WHERE user_id = dup_id;

    -- calendar_event_attendee(event_id, user_id) — unique constraint uq_event_attendee
    DELETE FROM calendar_event_attendee
    WHERE user_id = dup_id
      AND event_id IN (
        SELECT event_id FROM calendar_event_attendee WHERE user_id = keeper_id
      );
    UPDATE calendar_event_attendee SET user_id = keeper_id WHERE user_id = dup_id;

    -- auth table uses `id` (mirrors User.id), not user_id — delete duplicate's auth row
    DELETE FROM auth WHERE id = dup_id;

    -- tag has composite PK pk_id_user_id(id, user_id) — dedup first
    DELETE FROM tag
    WHERE user_id = dup_id
      AND id IN (SELECT id FROM tag WHERE user_id = keeper_id);
    UPDATE tag SET user_id = keeper_id WHERE user_id = dup_id;

    -- All other user_id-bearing tables: simple reassign (no uniqueness risk)
    UPDATE api_key                  SET user_id = keeper_id WHERE user_id = dup_id;
    UPDATE feedback                 SET user_id = keeper_id WHERE user_id = dup_id;
    UPDATE prompt                   SET user_id = keeper_id WHERE user_id = dup_id;
    UPDATE prompt_history           SET user_id = keeper_id WHERE user_id = dup_id;
    UPDATE "function"               SET user_id = keeper_id WHERE user_id = dup_id;
    UPDATE tool                      SET user_id = keeper_id WHERE user_id = dup_id;
    UPDATE model                     SET user_id = keeper_id WHERE user_id = dup_id;
    UPDATE skill                     SET user_id = keeper_id WHERE user_id = dup_id;
    UPDATE knowledge                 SET user_id = keeper_id WHERE user_id = dup_id;
    UPDATE file                      SET user_id = keeper_id WHERE user_id = dup_id;
    UPDATE folder                   SET user_id = keeper_id WHERE user_id = dup_id;
    UPDATE memory                   SET user_id = keeper_id WHERE user_id = dup_id;
    UPDATE note                     SET user_id = keeper_id WHERE user_id = dup_id;
    UPDATE chat                      SET user_id = keeper_id WHERE user_id = dup_id;
    UPDATE chat_file                SET user_id = keeper_id WHERE user_id = dup_id;
    UPDATE chat_message             SET user_id = keeper_id WHERE user_id = dup_id;
    UPDATE channel                  SET user_id = keeper_id WHERE user_id = dup_id;
    UPDATE channel_webhook          SET user_id = keeper_id WHERE user_id = dup_id;
    UPDATE "group"                  SET user_id = keeper_id WHERE user_id = dup_id;
    UPDATE calendar                 SET user_id = keeper_id WHERE user_id = dup_id;
    UPDATE calendar_event           SET user_id = keeper_id WHERE user_id = dup_id;
    UPDATE message                  SET user_id = keeper_id WHERE user_id = dup_id;
    UPDATE automation               SET user_id = keeper_id WHERE user_id = dup_id;
    UPDATE automation_run           SET user_id = keeper_id WHERE user_id = dup_id;
    UPDATE oauth_session            SET user_id = keeper_id WHERE user_id = dup_id;
    UPDATE shared_chat              SET user_id = keeper_id WHERE user_id = dup_id;

    -- access_grant uses principal_id (polymorphic: user id, group id, or '*')
    UPDATE access_grant SET principal_id = keeper_id
    WHERE principal_id = dup_id
      AND principal_id NOT IN (SELECT id FROM "group");

    -- Finally, delete the duplicate user + its auth row
    DELETE FROM "user" WHERE id = dup_id;

    RAISE NOTICE 'Dedup complete. Removed duplicate user %.', dup_id;
END $$;