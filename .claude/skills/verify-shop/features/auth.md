# Auth

Register, login, refresh token rotation, logout and CSRF. Design: `docs/design/shop-architecture.md` section 5.

## Path

The browser calls `localhost:3000/api/auth/*`. Next rewrites it to `api:8000/auth/*`. Drive it through `:3000`, not `:8000`: the refresh cookie has `Path=/api/auth` and is only sent on that path.

Every POST needs `Origin: http://localhost:3000`. After login, POSTs also need `X-CSRF-Token` equal to the `csrf_token` cookie.

## Recipes

```sh
H=(-H 'Content-Type: application/json' -H 'Origin: http://localhost:3000')  # bash or zsh array
E=curl-$RANDOM@example.com
curl -s -w ' %{http_code}\n' "${H[@]}" localhost:3000/api/auth/register -d "{\"email\":\"$E\",\"password\":\"correct-horse\",\"name\":\"C\"}"   # 201
curl -s -D - -o /dev/null "${H[@]}" localhost:3000/api/auth/login -d "{\"email\":\"$E\",\"password\":\"correct-horse\"}" | grep -i set-cookie
# access_token ... HttpOnly; Max-Age=900; Path=/; SameSite=lax; Secure
# refresh_token ... HttpOnly; Max-Age=1209600; Path=/api/auth; SameSite=strict; Secure
# csrf_token ... Path=/; SameSite=lax; Secure          (no HttpOnly, on purpose)
docker compose exec -T postgres psql -U app -d app -c "select email, left(password_hash,30) from users where email='$E'"
# $argon2id$v=19$m=65536,t=3,p=4
```

Right after `docker compose up`, the web can answer before the api does, and the proxy returns 500. Wait for `localhost:8000/health` to return 200 first.

## Automated coverage

- `apps/api/tests/test_auth.py`: real HTTP against `:3000`. Cookie attributes, wrong password, duplicate email (case-insensitive), 422s, logout then 401, refresh rotation, 30 s grace (204), reuse after grace revokes the family, foreign Origin 403, missing or foreign-session CSRF token 403. One test sleeps 31 s.
- `apps/web/e2e/auth.spec.ts`: signup → login → cookie flags in the browser → logout → `/api/auth/me` is 401 → `/account` redirects to `/login`. Screenshot `account.png`.

## Known limit

Access tokens are not checked against Redis (design choice). A copied access token stays valid up to 15 min after logout. The browser loses it at logout because the cookie is cleared.
