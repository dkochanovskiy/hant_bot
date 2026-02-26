import http from 'k6/http';
import { check, sleep } from 'k6';

// Настройки
const WEBHOOK_URL = 'https://dojo666.ru/webhook';
const VUS = 50;           // одновременных пользователей
const DURATION = '2m';    // длительность

function generateUpdate(chatId, message) {
  return {
    update_id: Math.floor(Math.random() * 1000000000),
    message: {
      message_id: 1,
      from: {
        id: chatId,
        is_bot: false,
        first_name: 'TestUser',
        username: 'tester',
        language_code: 'ru',
      },
      chat: { id: chatId, type: 'private' },
      date: Math.floor(Date.now() / 1000),
      ...message,
    },
  };
}

export const options = {
  vus: VUS,
  duration: DURATION,
  thresholds: {
    http_req_failed: ['rate < 0.01'], // ошибок <1%
    http_req_duration: ['p(95) < 2000'], // 95% быстрее 2с
  },
};

export default function () {
  const chatId = __VU + 1000000;

  // 1. /start
  const startRes = http.post(
    WEBHOOK_URL,
    JSON.stringify(generateUpdate(chatId, { text: '/start' })),
    { headers: { 'Content-Type': 'application/json' } }
  );

  check(startRes, { 'start status 200': (r) => r.status === 200 });

  sleep(1);

  // 2. Контакт
  const contactRes = http.post(
    WEBHOOK_URL,
    JSON.stringify(generateUpdate(chatId, {
      contact: { phone_number: '+79123456789', first_name: 'Test' }
    })),
    { headers: { 'Content-Type': 'application/json' } }
  );

  check(contactRes, { 'contact status 200': (r) => r.status === 200 });

  sleep(1);
}
