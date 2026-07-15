import { useEffect, useState } from 'react';

const PARTS = ['aslema', 'm3llm', 'cafe'];
const B64 = btoa(PARTS.join('\u0000'));

export default function ObfuscatedEmail({ className }: { className?: string }) {
  const [email, setEmail] = useState('');

  useEffect(() => {
    try {
      const decoded = atob(B64).split('\u0000');
      setEmail(decoded[0] + '@' + decoded[1] + '.' + decoded[2]);
    } catch {
      setEmail('');
    }
  }, []);

  return (
    <a
      href={email ? `mailto:${email}` : '#'}
      className={className}
      onClick={(e) => { if (!email) e.preventDefault(); }}
    >
      {email || 'Email'}
    </a>
  );
}
