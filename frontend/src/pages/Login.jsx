import { useState } from 'react';
import { entrar } from '../api.js';
import VerificacaoHumana from '../components/VerificacaoHumana.jsx';

// Acesso restrito aos operadores (quem aplica as vacinas); os pacientes não entram na plataforma.
export default function Login({ aoEntrar }) {
  const [erro, setErro] = useState('');
  const [ocupado, setOcupado] = useState(false);
  const [captcha, setCaptcha] = useState('');
  // Cada token da verificação vale para uma tentativa; após uma falha, o widget é recriado.
  const [tentativa, setTentativa] = useState(0);

  async function enviar(evento) {
    evento.preventDefault();
    const campos = new FormData(evento.currentTarget);
    setErro('');
    setOcupado(true);
    try {
      aoEntrar(await entrar(campos.get('usuario'), campos.get('senha'), captcha));
    } catch (falha) {
      setErro(falha.message);
      setCaptcha('');
      setTentativa((valor) => valor + 1);
      setOcupado(false);
    }
  }

  return (
    <main className="login">
      <form className="login-cartao" onSubmit={enviar}>
        <img className="login-logo" src="/logo.svg" alt="" />
        <h1>SIGV</h1>
        <p className="subtitulo">Sistema Inteligente de Gestão da Vacinação. Entre com sua conta de operador.</p>
        {erro && <p className="mensagem erro" role="alert">{erro}</p>}
        <label>Usuário<input name="usuario" autoComplete="username" required /></label>
        <label>Senha<input type="password" name="senha" autoComplete="current-password" required /></label>
        <VerificacaoHumana key={tentativa} aoVerificar={setCaptcha} />
        <button type="submit" className="primario" disabled={ocupado || !captcha}>{ocupado ? 'Entrando...' : 'Entrar'}</button>
      </form>
    </main>
  );
}
