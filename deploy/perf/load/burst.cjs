const fs = require('node:fs');
const net = require('node:net');


const [address, portText, coupon, tokenPath, output, count] = process.argv.slice(2);
const expected = Number(count);
const port = Number(portText);
const origin = Date.now() - performance.now();
const sockets = [];

function parseResponse(buffer) {
  const headerEnd = buffer.indexOf('\r\n\r\n');
  if (headerEnd < 0) throw new Error('Incomplete HTTP headers');
  const lines = buffer.subarray(0, headerEnd).toString().split('\r\n');
  const status = Number(lines[0].split(' ')[1]);
  const headers = new Map(lines.slice(1).map(line => {
    const colon = line.indexOf(':');
    return [line.slice(0, colon).toLowerCase(), line.slice(colon + 1).trim()];
  }));
  let body = buffer.subarray(headerEnd + 4);
  if (headers.get('transfer-encoding') === 'chunked') {
    let offset = 0;
    const chunks = [];
    for (;;) {
      const end = body.indexOf('\r\n', offset);
      if (end < 0) throw new Error('Incomplete chunk size');
      const length = parseInt(body.subarray(offset, end).toString().split(';')[0], 16);
      if (!Number.isSafeInteger(length) || length < 0) throw new Error('Invalid chunk size');
      if (length === 0) break;
      const begin = end + 2;
      if (body[begin + length] !== 13 || body[begin + length + 1] !== 10) {
        throw new Error('Incomplete chunk payload');
      }
      chunks.push(body.subarray(begin, begin + length));
      offset = begin + length + 2;
    }
    body = Buffer.concat(chunks);
  } else if (headers.has('content-length') && body.length !== Number(headers.get('content-length'))) {
    throw new Error('Incomplete HTTP body');
  }
  const result = JSON.parse(body.toString());
  return { status, accepted: status === 200 && result.code === 1 && Boolean(result.data),
    soldOut: status === 200 && result.code === 0 && result.msg === '秒杀券已抢完',
    requestId: headers.get('x-request-id') || '' };
}

async function dial(address, token, index) {
  const socket = net.createConnection({ host: address, port });
  socket.setNoDelay(true);
  socket.setTimeout(15000);
  const item = {
    index, socket, started: 0, ended: 0, chunks: [],
    request: Buffer.from(
      `POST /user/seckillCoupon/claim/${coupon} HTTP/1.1\r\nHost: ${address}:${port}\r\n` +
      'Accept: application/json\r\nAccept-Encoding: identity\r\nContent-Length: 0\r\nConnection: close\r\n' +
      `X-Latency-Probe: lc-${index + 1}\r\nauthentication: ${token}\r\n\r\n`
    ),
  };
  sockets.push(item);
  item.finished = new Promise(resolve => {
    const settle = (status, accepted, socketOutcome = "") => {
      if (item.ended) return;
      item.ended = performance.now();
      item.status = status;
      item.accepted = accepted;
      item.socketOutcome = socketOutcome;
      resolve();
    };
    socket.on('data', chunk => item.chunks.push(chunk));
    socket.once('end', () => {
      try {
        const {status, accepted, soldOut, requestId} = parseResponse(Buffer.concat(item.chunks));
        item.soldOut = soldOut;
        item.requestId = requestId;
        settle(status, accepted);
      } catch {
        settle(0, false, item.chunks.length ? "invalid_http_response" : "end_without_http_response");
      }
    });
    socket.once('error', error => settle(0, false, error.code || 'socket_error'));
    socket.once('close', () => settle(0, false, 'closed_without_response'));
    socket.once('timeout', () => socket.destroy(Object.assign(new Error('Connection timed out.'), {code: 'ETIMEDOUT'})));
  });
  await new Promise((resolve, reject) => {
    socket.once('connect', resolve);
    socket.once('error', reject);
  });
}

async function run() {
  if (!/^\d{1,9}$/.test(coupon)) throw new Error('Expected a numeric test coupon ID.');
  const rows = fs.readFileSync(tokenPath, 'utf8').trim().split(/\r?\n/);
  if (rows.shift() !== 'user_id,authentication') throw new Error('Unexpected token CSV header.');
  const users = rows.slice(0, expected).map(row => row.split(','));
  if (users.length !== expected || new Set(users.map(x => x[0])).size !== expected ||
      new Set(users.map(x => x[1])).size !== expected ||
      users.some(([id, token]) => !/^\d+$/.test(id) || !/^[\w-]+\.[\w-]+\.[\w-]+$/.test(token))) {
    throw new Error(`Expected exactly ${expected} unique, well-formed user tokens.`);
  }
  if (!net.isIPv4(address) || !/^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)/.test(address) ||
      !Number.isInteger(port) || port < 1 || port > 65535 || !Number.isInteger(expected) || expected < 1) {
    throw new Error('Usage: burst.cjs SERVICE_PRIVATE_IPV4 PORT COUPON users.csv result.jtl COUNT');
  }
  if (fs.existsSync(output)) throw new Error('Select a new result filename.');
  for (const [,token] of users) {
    const claims = JSON.parse(Buffer.from(token.split('.')[1], 'base64url'));
    if (claims.exp * 1000 < Date.now() + 60000) throw new Error('Regenerate expired test tokens.');
  }
  try {
    for (let start = 0; start < expected; start += 40) {
      await Promise.all(users.slice(start, start + 40).map(([, token], idx) => dial(address, token, start + idx)));
    }
    if (sockets.some(({socket, ended}) => socket.destroyed || !socket.writable || ended)) {
      throw new Error('Some connections closed before the burst. No claim requests were sent.');
    }
    console.log(`All ${expected} TCP connections are ready; releasing one claim request per user.`);
    for (const item of sockets) {
      item.started = performance.now();
      item.socket.write(item.request);
    }
    await Promise.all(sockets.map(item => item.finished));
    const lines = ['timeStamp,elapsed,label,responseCode,threadName,success,socketOutcome,requestId,soldOut'];
    for (const item of sockets) {
      lines.push([Math.round(origin + item.started), Math.round(item.ended - item.started),
        item.accepted ? '受理' : '失败', item.status, `async-${item.index + 1}`, item.accepted, item.socketOutcome, item.requestId || '', Boolean(item.soldOut)].join(','));
    }
    fs.writeFileSync(output, lines.join('\n') + '\n', {flag: 'wx'});
    console.log('Claim requests completed:', sockets.filter(item => item.accepted).length, 'accepted.');
  } finally {
    for (const {socket} of sockets) socket.destroy();
  }
}

run().catch(error => {
  process.stderr.write(error.message + '\n');
  process.exitCode = 1;
});
