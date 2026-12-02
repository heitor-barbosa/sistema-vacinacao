import { useEffect, useRef, useState } from 'react';

// Chave pública do widget do Cloudflare Turnstile. Sem VITE_TURNSTILE_SITE_KEY, usa a chave de teste, que sempre aprova.
const CHAVE_SITE = import.meta.env.VITE_TURNSTILE_SITE_KEY || '1x00000000000000000000AA';
const URL_SCRIPT = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';

let carregamento;

// Carrega o script da Cloudflare uma única vez, mesmo que o login seja aberto várias vezes.
function carregarTurnstile() {
  carregamento ??= new Promise((resolver, rejeitar) => {
    const script = document.createElement('script');
    script.src = URL_SCRIPT;
    script.async = true;
    script.onload = () => resolver(window.turnstile);
    script.onerror = () => {
      carregamento = undefined;
      rejeitar(new Error('Não foi possível carregar a verificação.'));
    };
    document.head.appendChild(script);
  });
  return carregamento;
}

// Campo "sou humano": entrega o token do widget em aoVerificar, ou '' quando ele expira ou falha.
export default function VerificacaoHumana({ aoVerificar }) {
  const caixa = useRef(null);
  const [erro, setErro] = useState('');

  useEffect(() => {
    let ativo = true;
    let widget;

    carregarTurnstile()
      .then((turnstile) => {
        if (!ativo) return;
        widget = turnstile.render(caixa.current, {
          sitekey: CHAVE_SITE,
          language: 'pt-br',
          callback: aoVerificar,
          'expired-callback': () => aoVerificar(''),
          'error-callback': () => aoVerificar(''),
        });
      })
      .catch(() => setErro('Não foi possível carregar a verificação "sou humano". Verifique a conexão e recarregue a página.'));

    return () => {
      ativo = false;
      if (widget !== undefined) window.turnstile.remove(widget);
    };
  }, [aoVerificar]);

  return (
    <div className="verificacao-humana">
      <div ref={caixa} />
      {erro && <p className="mensagem erro" role="alert">{erro}</p>}
    </div>
  );
}
