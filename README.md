# A.R.G.U.S.

Monitoramento local do computador e assistente de voz local para Windows.

## Assistente local

- O chat usa o Ollama em `127.0.0.1` com o modelo `qwen3:1.7b` por padrão. As conversas não são enviadas a uma API na nuvem.
- A palavra de ativação **Bala** e o reconhecimento do comando usam Vosk localmente. O áudio é processado em memória e não é salvo.
- No painel do assistente, use o seletor **Microfone** para pesquisar/escolher qualquer entrada conectada. A lista é verificada automaticamente a cada 2 segundos e também pode ser atualizada pelo botão; a escolha é salva localmente.
- Diga **“Bala, música”** para abrir o Spotify, **“Bala, mudar música”** para avançar e **“Bala, pausar música”** para pausar. Para buscar uma faixa, diga **“Bala, toque [nome da música]”**, opcionalmente seguido de **“do [artista]”**; por exemplo, “Bala, toque Atemporal do DJ Yuri Red Copa”. A busca e a reprodução são feitas no Spotify e não pedem aprovação por comando.
- Para buscar e tocar faixas, conecte sua conta pelo botão **Conectar Spotify** no painel. A conexão usa o fluxo PKCE: você informa o Client ID de um app Spotify e autoriza sua conta uma vez no navegador. Cadastre `http://127.0.0.1:8765/callback` como Redirect URI no app. Os tokens ficam localmente em `database/spotify_auth.json`, ignorado pelo Git. O controle de reprodução pela API exige Spotify Premium.
- O A.R.G.U.S. abre numa janela compacta e fica também na área de notificações do Windows. O microfone pode ser pausado pelo botão ou pelo menu da bandeja.
- O primeiro uso registra o aplicativo para iniciar na sessão do Windows. Use **Desativar início com Windows** na bandeja para remover essa configuração.
- Ações disponíveis no primeiro MVP: consultar o estado do sistema, abrir/controlar mídia e controlar a webcam. As ações de Spotify não pedem confirmação. Ativar a webcam pede aprovação de uso único.
- O assistente não executa comandos arbitrários no terminal nem altera/apaga arquivos. Novas ações precisam ser adicionadas explicitamente.

## Instalação no Windows

1. Crie um ambiente virtual e instale as dependências:

   `python -m pip install -r requirements-dev.txt`

2. Instale [Ollama](https://ollama.com/download) e baixe o modelo local:

   `ollama pull qwen3:1.7b`

   O A.R.G.U.S. conecta ao serviço local do Ollama em `http://127.0.0.1:11434`. Você pode trocar o modelo com a variável de ambiente `ARGUS_OLLAMA_MODEL`.

3. Baixe o modelo de português `vosk-model-small-pt-0.3` na [lista oficial de modelos Vosk](https://alphacephei.com/vosk/models) e extraia a pasta para:

   `models/vosk-model-small-pt-0.3`

   A palavra “Bala” é experimental: ruído e pronúncia podem causar ativações falsas ou falhas de reconhecimento. O botão da bandeja pausa o microfone.

4. Inicie a interface:

   `python main.py`

Não há tela de login do aplicativo. A API local opcional continua separada e exige o token descrito abaixo.

## API local

Execute `python api_server.py`. Ela escuta somente em `127.0.0.1` e exige o cabeçalho `X-API-Key`. O token é criado em `database/api_token.txt` (ou pode ser definido por `ARGUS_API_TOKEN`) e não deve ser compartilhado ou versionado.

A localização por IP é consultada no máximo a cada cinco minutos. A métrica de GPU só aparece quando há suporte NVML; o sistema não simula uso de GPU.

## Desenvolvimento

Execute `python -m pytest -q`.
