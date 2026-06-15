# Chat ao vivo com FastAPI, WebSockets e Redis

O chat roda como um servico separado do Flask para manter a aplicacao atual estavel.

## Instalar dependencias

```powershell
pip install -r requirements.txt
```

## Subir Redis

Com Docker:

```powershell
docker run --name fluir-redis -p 6379:6379 redis:7
```

Se o Redis nao estiver disponivel, o chat ainda funciona localmente usando memoria do proprio processo.

## Rodar o chat

```powershell
uvicorn chat_fastapi:app --reload --host 127.0.0.1 --port 8001
```

Depois, acesse:

```text
http://127.0.0.1:8001/chat
```

Pelo sistema Flask, o menu `Chat` redireciona o usuario logado para essa tela.

## Chats privados

A tela possui o botao `Abrir chat`. Ele lista os usuarios cadastrados no mesmo porto e abre uma sala privada entre o usuario logado e a pessoa escolhida.

O botao `Chat geral` volta para a sala geral do porto.
