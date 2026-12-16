const language = document.querySelector('#example-language');
const content = document.querySelector('#example-content');
const link = document.querySelector('#example-link');
const copy = document.querySelector('#copy-example');
const status = document.querySelector('#copy-status');

const examples = {
  curl: [document.querySelector('#curl-command').textContent, '#exemplo', 'Configurar o envio com cURL'],
  node: [document.querySelector('#codigo-node').textContent, '#exemplo-node', 'Ver instruções de Node.js'],
  python: [document.querySelector('#codigo-python').textContent, '#exemplo-python', 'Ver instruções de Python'],
  php: [document.querySelector('#codigo-php').textContent, '#exemplo-php', 'Ver instruções de PHP']
};

function renderExample() {
  const [command, destination, label] = examples[language.value];
  content.textContent = command;
  link.href = destination;
  link.textContent = label;
  status.textContent = '';
}

language.addEventListener('change', renderExample);
link.addEventListener('click', () => {
  const example = document.querySelector(link.hash);
  if (example instanceof HTMLDetailsElement) example.open = true;
});
copy.hidden = !navigator.clipboard;
copy.addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText(content.textContent);
    status.textContent = 'Copiado';
  } catch {
    status.textContent = 'Selecione e copie o código.';
  }
});
renderExample();
document.querySelector('.example-controls').hidden = false;
