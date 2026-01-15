// Função para atualizar quantidade no seletor de produtos
function updateQuantity(btn, change, max) {
    const container = btn.parentElement;
    const input = container.querySelector('.qty-input');
    let value = parseInt(input.value);
    let newValue = value + change;

    if (newValue < 1) newValue = 1;
    if (max && newValue > max) newValue = max;

    input.value = newValue;
}
