import http from 'k6/http';
import { check } from 'k6';

export const options = {
  vus: Number(__ENV.VUS || 10),
  duration: __ENV.DURATION || '30s',
};

export default function () {
  const url = __ENV.TARGET;
  const res = http.get(url, { tags: { target: url } });
  check(res, { 'status < 400': (r) => r.status < 400 });
}
