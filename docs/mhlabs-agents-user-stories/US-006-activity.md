# US-006 — `shared/models/activity.py`

```
You are implementing US-006: the canonical Activity wire-shape shared with fastapi-boilerplate,
and wiring the real from_activity()/to_activity() implementations back into pydantic_io.py.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §7  (Canonical I/O Schemas — the Activity/ActivitySet/ChannelAccount/ConversationAccount/
       Attachment models, and "practical effect" paragraph on ownership)
  §5  (Constants — ACTIVITY_TYPE_*, CHANNEL_ROLE_*)
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/constants.py       (US-001)
  src/mhlabs_agents/shared/models/pydantic_io.py (US-005 — contains the stubbed
                                                            from_activity()/to_activity())

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase2-activity

STEP 4 — Create src/mhlabs_agents/shared/models/activity.py implementing, EXACTLY per
  SPEC.md §7: ChannelAccount, ConversationAccount(ChannelAccount), Attachment, Activity
  (populate_by_name=True, from_ aliased to "from"), ActivitySet.

STEP 5 — Update shared/models/pydantic_io.py:
  - AgentInput.from_activity(cls, activity, thread_id=None): build AgentInput from an inbound
    Activity — messages=[{"role": activity.from_.role or CHANNEL_ROLE_USER, "content": activity.text}],
    thread_id defaults to activity.conversation.id if not passed explicitly.
  - AgentOutput.to_activity(self, watermark): build one ACTIVITY_TYPE_MESSAGE Activity from the
    full AgentOutput — id=self.trace_id, from_=ChannelAccount(id=self.agent_name, role=CHANNEL_ROLE_ASSISTANT),
    conversation=ConversationAccount(id=self.thread_id), text from the last assistant message.
  - AgentStreamChunk.to_activity(self): STREAM_EVENT_TOKEN/STREAM_EVENT_AGENT_STEP -> an
    ACTIVITY_TYPE_TYPING Activity with content_delta in channel_data; STREAM_EVENT_DONE ->
    delegate to self.final_output.to_activity(watermark=str(self.sequence)).
  Remove the NotImplementedError stubs from US-005 entirely — no placeholder should remain.

STEP 6 — Verify:
  python -c "
  from datetime import datetime, timezone
  from mhlabs_agents.shared.models.activity import Activity, ChannelAccount, ConversationAccount
  from mhlabs_agents.shared.models.pydantic_io import AgentInput, AgentOutput, ExampleResearchResult
  activity = Activity(
      id='a1', timestamp=datetime.now(timezone.utc),
      **{'from': ChannelAccount(id='u1', role='user')},
      conversation=ConversationAccount(id='thread-1'),
      text='hello',
  )
  inp = AgentInput.from_activity(activity)
  assert inp.thread_id == 'thread-1'
  out = AgentOutput(
      trace_id='t1', thread_id='thread-1', agent_name='example_research', status='success',
      messages=[{'role': 'assistant', 'content': 'done'}],
      result=ExampleResearchResult(summary='s'),
      started_at=datetime.now(timezone.utc), completed_at=datetime.now(timezone.utc),
  )
  round_trip = out.to_activity(watermark='1')
  assert round_trip.conversation.id == 'thread-1'
  print('activity.py round-trip OK')
  "

STEP 7 — git add -A
          git commit -m "US-006: shared/models/activity.py per SPEC.md §7, wire real from_activity()/to_activity()"
          git push origin feature/phase2-activity

ACCEPTANCE CRITERIA:
- Activity/ActivitySet match §7 exactly, including the "from" field alias.
- No NotImplementedError stubs remain anywhere in pydantic_io.py after this story.
- from_activity()/to_activity() round-trip thread_id/conversation.id correctly (this is the
  identity fastapi-boilerplate depends on — do not break it).
- No hardcoded strings outside constants.py (use ACTIVITY_TYPE_*/CHANNEL_ROLE_* constants, not
  literal "message"/"user"/"assistant" strings).
- ruff clean.
```
