"""Numbers for the dashboard. It never returns message text, titles or visitor IDs.

The only words shown are feedback comments, which users write for the Alumnx team,
and the AI's one-line reason for each chat, which is told to leave out personal details."""
from . import config, db

SINCE = "created_at >= now() - make_interval(days => %(days)s)"


def load_conversation(short_id):
    """Tokens and cost for each question in one chat, stage by stage."""
    return db.rows("""
        SELECT m.id, m.created_at, m.category, m.ai_sentiment, m.answered,
               COALESCE((SELECT jsonb_agg(jsonb_build_object('stage', stage, 'model', model,
                            'input_tokens', input_tokens, 'output_tokens', output_tokens, 'cost_usd', cost_usd) ORDER BY id)
                         FROM llm_calls WHERE message_id = m.id), '[]') AS usage
        FROM messages m JOIN conversations c ON c.id = m.conversation_id
        WHERE left(c.id::text, 8) = %s AND m.role = 'assistant' ORDER BY m.id""", (short_id,))


def load(days):
    # The last 24 hours are shown by hour, longer periods by day.
    params = {"days": days, "step": "hour" if days == 1 else "day"}
    return {
        "usd_to_inr": config.USD_TO_INR,
        "totals": db.one(f"""
            SELECT (SELECT count(*) FROM conversations WHERE {SINCE}) AS conversations,
                   (SELECT count(*) FROM messages WHERE role = 'assistant' AND {SINCE}) AS questions,
                   (SELECT count(*) FROM messages WHERE answered IS FALSE AND {SINCE}) AS unanswered,
                   (SELECT count(*) FROM resumes WHERE {SINCE}) AS resumes,
                   (SELECT COALESCE(sum(input_tokens), 0) FROM llm_calls WHERE {SINCE}) AS input_tokens,
                   (SELECT COALESCE(sum(output_tokens), 0) FROM llm_calls WHERE {SINCE}) AS output_tokens,
                   (SELECT COALESCE(sum(cost_usd), 0) FROM llm_calls WHERE {SINCE}) AS cost_usd""", params),
        "categories": db.rows(f"""
            SELECT category AS name, count(*) AS count, count(*) FILTER (WHERE answered IS FALSE) AS unanswered
            FROM messages WHERE category IS NOT NULL AND {SINCE} GROUP BY 1 ORDER BY 2 DESC, 1""", params),
        # A chat counts once: Human Provided if the user rated it, otherwise the AI's latest judgement.
        "sentiment": db.rows(f"""
            SELECT CASE WHEN feedback IS NOT NULL THEN 'human' ELSE 'ai' END AS source,
                   COALESCE(feedback, ai.latest) AS sentiment, topic.name AS topic, count(*) AS count
            FROM conversations c LEFT JOIN LATERAL (
                SELECT ai_sentiment AS latest FROM messages
                WHERE conversation_id = c.id AND ai_sentiment IS NOT NULL ORDER BY id DESC LIMIT 1) ai ON true
            CROSS JOIN LATERAL (
                SELECT COALESCE(mode() WITHIN GROUP (ORDER BY category), 'Not labelled') AS name
                FROM messages WHERE conversation_id = c.id) topic
            WHERE COALESCE(feedback, ai.latest) IS NOT NULL AND {SINCE}
            GROUP BY 1, 2, 3 ORDER BY 4 DESC, 3""", params),
        # Every day is listed, also days with no activity, so the chart has no hidden gaps.
        "activity": db.rows(f"""
            WITH q AS (SELECT date_trunc(%(step)s, created_at AT TIME ZONE 'Asia/Kolkata') AS t, count(*) AS n
                       FROM messages WHERE role = 'assistant' AND {SINCE} GROUP BY 1),
                 c AS (SELECT date_trunc(%(step)s, created_at AT TIME ZONE 'Asia/Kolkata') AS t, count(*) AS n
                       FROM conversations WHERE {SINCE} GROUP BY 1),
                 u AS (SELECT date_trunc(%(step)s, created_at AT TIME ZONE 'Asia/Kolkata') AS t,
                              sum(input_tokens + output_tokens) AS tokens, sum(cost_usd) AS cost
                       FROM llm_calls WHERE {SINCE} GROUP BY 1)
            SELECT to_char(s.t, 'YYYY-MM-DD"T"HH24:MI') AS time, COALESCE(c.n, 0) AS conversations, COALESCE(q.n, 0) AS questions,
                   COALESCE(u.tokens, 0) AS tokens, COALESCE(u.cost, 0) AS cost_usd
            FROM generate_series(
                     date_trunc(%(step)s, (now() - make_interval(days => %(days)s)) AT TIME ZONE 'Asia/Kolkata')
                         + ('1 ' || %(step)s)::interval,
                     date_trunc(%(step)s, now() AT TIME ZONE 'Asia/Kolkata'), ('1 ' || %(step)s)::interval) AS s(t)
            LEFT JOIN c ON c.t = s.t LEFT JOIN q ON q.t = s.t LEFT JOIN u ON u.t = s.t ORDER BY s.t""", params),
        "stages": db.rows(f"""
            SELECT stage, model, count(*) AS calls, sum(input_tokens) AS input_tokens,
                   sum(output_tokens) AS output_tokens, sum(cost_usd) AS cost_usd
            FROM llm_calls WHERE {SINCE} GROUP BY 1, 2 ORDER BY 6 DESC""", params),
        "conversations": db.rows("""
            SELECT left(c.id::text, 8) AS id, c.updated_at, c.feedback, c.feedback_comment, m.*, u.*
            FROM conversations c
            CROSS JOIN LATERAL (
                SELECT count(*) AS questions, count(*) FILTER (WHERE answered IS FALSE) AS unanswered,
                       mode() WITHIN GROUP (ORDER BY category) AS main_category,
                       (array_agg(ai_sentiment ORDER BY id DESC) FILTER (WHERE ai_sentiment IS NOT NULL))[1] AS ai_latest,
                       (array_agg(ai_reason ORDER BY id DESC) FILTER (WHERE ai_sentiment IS NOT NULL))[1] AS ai_reason
                FROM messages WHERE conversation_id = c.id AND role = 'assistant') m
            CROSS JOIN LATERAL (
                SELECT COALESCE(sum(input_tokens + output_tokens), 0) AS tokens, COALESCE(sum(cost_usd), 0) AS cost_usd
                FROM llm_calls WHERE conversation_id = c.id) u
            WHERE c.updated_at >= now() - make_interval(days => %(days)s)
            ORDER BY c.updated_at DESC LIMIT 100""", params),
    }
