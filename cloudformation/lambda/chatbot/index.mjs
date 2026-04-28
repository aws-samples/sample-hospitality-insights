/**
 * Streaming chatbot Lambda function.
 * Receives user messages via API Gateway (streaming mode), invokes AgentCore,
 * and streams the response back. Agent ARN is set as an env var by the
 * agentcore deploy script.
 */
import { BedrockAgentCoreClient, InvokeAgentRuntimeCommand } from '@aws-sdk/client-bedrock-agentcore';

const agentClient = new BedrockAgentCoreClient();
const AGENT_RUNTIME_ARN = process.env.AGENT_RUNTIME_ARN || '';

export const handler = awslambda.streamifyResponse(
  async (event, responseStream, _context) => {
    const httpMeta = {
      statusCode: 200,
      headers: {
        'Content-Type': 'text/event-stream',
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Headers': 'Content-Type,Authorization',
        'Access-Control-Allow-Methods': 'POST,OPTIONS',
        'Cache-Control': 'no-cache',
      },
    };

    responseStream = awslambda.HttpResponseStream.from(responseStream, httpMeta);

    const method = event.httpMethod || event.requestContext?.http?.method || '';
    if (method === 'OPTIONS') {
      responseStream.write('');
      responseStream.end();
      return;
    }

    let body;
    try {
      body = JSON.parse(event.body || '{}');
    } catch {
      responseStream.write(JSON.stringify({ error: true, message: 'Invalid JSON body' }));
      responseStream.end();
      return;
    }

    const userMessage = (body.message || '').trim();
    if (!userMessage) {
      responseStream.write(JSON.stringify({ error: true, message: 'message is required' }));
      responseStream.end();
      return;
    }

    if (!AGENT_RUNTIME_ARN) {
      responseStream.write(JSON.stringify({ error: true, message: 'Agent runtime not configured. Deploy the AgentCore agent first.' }));
      responseStream.end();
      return;
    }

    const sessionId = event.requestContext?.authorizer?.claims?.sub;

    try {
      const payload = JSON.stringify({ prompt: userMessage, session_id: sessionId });

      const command = new InvokeAgentRuntimeCommand({
        agentRuntimeArn: AGENT_RUNTIME_ARN,
        runtimeSessionId: sessionId,
        payload: Buffer.from(payload),
      });

      const response = await agentClient.send(command);
      const contentType = response.contentType || '';

      responseStream.write(`data: ${JSON.stringify({ sessionId })}\n\n`);

      if (contentType.includes('text/event-stream') && response.response?.[Symbol.asyncIterator]) {
        for await (const chunk of response.response) {
          if (chunk) {
            const text = typeof chunk === 'string' ? chunk : new TextDecoder().decode(chunk);
            responseStream.write(`data: ${JSON.stringify({ chunk: text })}\n\n`);
          }
        }
      } else if (response.response) {
        const chunks = [];
        if (response.response[Symbol.asyncIterator]) {
          for await (const chunk of response.response) {
            chunks.push(typeof chunk === 'string' ? chunk : new TextDecoder().decode(chunk));
          }
        }
        const fullResponse = chunks.join('');
        let reply;
        try {
          const parsed = JSON.parse(fullResponse);
          reply = parsed.message || parsed.response || parsed.output || fullResponse;
          if (typeof reply === 'object') {
            const content = reply.content || reply;
            reply = Array.isArray(content) ? content.map(c => c.text || '').join('') : JSON.stringify(reply);
          }
        } catch {
          reply = fullResponse;
        }
        responseStream.write(`data: ${JSON.stringify({ chunk: reply })}\n\n`);
      }

      responseStream.write('data: [DONE]\n\n');
    } catch (e) {
      console.error('Error invoking agent:', e);
      responseStream.write(`data: ${JSON.stringify({ error: true, message: e.message })}\n\n`);
    }

    responseStream.end();
  }
);
