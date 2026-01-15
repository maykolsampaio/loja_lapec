from flask import Flask, session, redirect, url_for, request, render_template, flash
import os
import json
import firebase_admin
from firebase_admin import credentials
from firebase_admin import firestore

SERVICE_ACCOUNT_PATH = "firebase.json"

# Use a service account.
cred = credentials.Certificate(SERVICE_ACCOUNT_PATH)

app = firebase_admin.initialize_app(cred)

db = firestore.client()

app = Flask(__name__)
# Chave secreta obrigatória para sessões seguras
# Deve ser aleatória e mantida em segredo (gerada por secrets.token_hex() por exemplo)
app.secret_key = os.urandom(24) # Usamos urandom para simular uma chave secreta forte

def load_products():
    try:
        # Busca todos os produtos da coleção 'products'
        products_ref = db.collection('products')
        products_docs = products_ref.stream()
        
        # Busca todos os itens de inventário da coleção 'inventory'
        inventory_ref = db.collection('inventory')
        inventory_docs = inventory_ref.stream()
        
        # Cria um dicionário de inventário: productId -> quantity
        inventory = {}
        for doc in inventory_docs:
            data = doc.to_dict()
            product_id = data.get('productId')
            if product_id:
                inventory[str(product_id)] = data.get('quantity', 0)
        
        # Cria o dicionário de produtos com quantidade do inventário
        products = {}
        for doc in products_docs:
            product_data = doc.to_dict()
            product_id = product_data.get('id')
            if product_id:
                # Adiciona a quantidade do inventário ao produto
                product_data['quantity'] = inventory.get(str(product_id), 0)
                products[int(product_id)] = product_data
        
        return products
    
    except Exception as e:
        print(f"Erro ao carregar produtos do Firestore: {e}")
        return {}

# PRODUCTS agora é carregado dinamicamente do Firestore em cada requisição

# --- Rota de Configurações (Idioma e Tema) ---
@app.route('/settings/language/<lang>')
def set_language(lang):
    # Armazena o idioma na sessão para fácil acesso
    session['language'] = lang
    flash("Idioma atualizado com sucesso.", 'info')
    return redirect(url_for('index'))

@app.route('/settings/theme/<theme>')
def set_theme(theme):
    # Armazena o tema na sessão (similar ao idioma)
    session['theme'] = theme
    flash("Tema atualizado com sucesso.", 'info')
    return redirect(url_for('index'))

# --- Rotas Principais ---
@app.route('/')
def index():
    # Obtém o tema da sessão, se existir, senão usa 'dark' como padrão
    theme = session.get('theme', 'dark')
    
    # Obtém o idioma da sessão, se existir, senão usa 'pt' como padrão
    lang = session.get('language', 'pt')

    # Carrega produtos do Firestore e exibe a página inicial
    products = load_products()
    return render_template('index.html', products=products, current_theme=theme, current_lang=lang)

# --- Rotas de Autenticação (Sessões e Flash) ---
@app.route('/login', methods=['GET', 'POST'])
def login():
    # Valida e processa o formulário de login (usando request.method e request.form) [3, 4]
    if request.method == 'POST':
        username = request.form.get('username') # Acessa dados do formulário via request.form [4, 5]
        password = request.form.get('password')

        # Lógica de validação simples (apenas para fins de exemplo)
        if username == 'user' and password == 'pass':
            session['logged_in'] = True # Armazena estado na sessão [6]
            session['user_id'] = username
            flash('Login realizado com sucesso!', 'success') # Adiciona mensagem flash [7]
            return redirect(url_for('index'))
        else:
            flash('Credenciais inválidas.', 'error') # Mensagem de erro [8]
            # O template deve usar get_flashed_messages() para exibir este erro [8-10]

    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('logged_in', None) # Remove o status de login da sessão
    session.pop('user_id', None)
    flash('Você saiu do sistema.', 'info')
    return redirect(url_for('index')) # Redireciona usando redirect e url_for [11, 12]

# --- Carrinho de Compras (Sessões) ---
@app.route('/add_to_cart/<int:product_id>', methods=['POST', 'GET'])
def add_to_cart(product_id):
    # Inicializa o carrinho se não existir
    if 'cart' not in session:
        session['cart'] = {}
    # Obtém a quantidade do formulário (padrão 1)
    quantity = int(request.form.get('quantity', 1))
    # Adiciona item ao carrinho (armazenado na sessão)
    products = load_products()
    product = products.get(product_id)
    if product:
        # Converte product_id para string para consistência no session storage
        cart_key = str(product_id)
        session['cart'][cart_key] = session['cart'].get(cart_key, 0) + quantity
        flash(f'{quantity}x {product["name"]} adicionado(s) ao carrinho.', 'info')
    # Redireciona de volta para a página de onde veio (simulação)
    return redirect(url_for('index'))

@app.route('/cart')
def view_cart():
    cart_items = []
    total = 0
    cart = session.get('cart', {})
    products = load_products()
    
    for id, qty in cart.items():
        # Converte id de string para int para buscar no dicionário products
        product_id = int(id)
        if product_id in products:
            item = products[product_id]
            subtotal = item['price'] * qty
            image_url = item.get('thumbnail', {}).get('url', 'https://placehold.co/300x300?text=No+Image')
            cart_items.append({
                'name': item['name'], 
                'qty': qty, 
                'price': item['price'], 
                'subtotal': subtotal, 
                'image': image_url
            })
            total += subtotal
    
    
    # Recupera informações salvas na sessão
    shipping_address = session.get('shipping_address')
    payment_method = session.get('payment_method')

    return render_template('cart.html', cart_items=cart_items, total=total, 
                           shipping_address=shipping_address, payment_method=payment_method)

# --- Cadastro de Informações Sensíveis (Cookies) ---

@app.route('/save_details', methods=['POST'])
def save_details():
    shipping = request.form.get('shipping')
    payment = request.form.get('payment')
    
    # Armazena na sessão ao invés de cookies
    session['shipping_address'] = shipping
    session['payment_method'] = payment

    flash('Endereço e método de pagamento salvos.', 'success')
    return redirect(url_for('view_cart'))

# --- Checkout ---
@app.route('/checkout')
def checkout():
    if not session.get('logged_in'):
        flash("Você precisa estar logado para finalizar a compra.", 'error')
        return redirect(url_for('login'))

    # Lógica de processamento... limpa o carrinho
    session.pop('cart', None)
    flash("Pedido realizado com sucesso!", 'success')
    return redirect(url_for('index'))



@app.route("/add-all-data-firestore")
def add_all_data_firestore():
    # Caminho correto para o arquivo JSON na pasta static
    filepath = os.path.join(os.path.dirname(__file__), 'static', 'dados.json')
    
    # Verifica se o arquivo existe
    if not os.path.exists(filepath):
        flash("Arquivo de dados não encontrado.", "error")
        return redirect(url_for('index'))

    with open(filepath, 'r', encoding='utf-8') as f:
        full_data = json.load(f)

    batch = db.batch()
    count = 0
    BATCH_LIMIT = 400  # Limite de segurança (Firestore aceita até 500)
    total_added = 0

    # Itera sobre cada chave do JSON como uma coleção (ex: categories, products, inventory, media)
    for collection_name, items in full_data.items():
        collection_ref = db.collection(collection_name)
        
        for item in items:
            # Usa 'id' do item como ID do documento se existir, caso contrário gera ID auto
            if 'id' in item:
                doc_ref = collection_ref.document(str(item['id']))
            else:
                doc_ref = collection_ref.document()
            
            batch.set(doc_ref, item)
            count += 1
            total_added += 1
            
            # Commit parcial para evitar estourar o limite do batch
            if count >= BATCH_LIMIT:
                batch.commit()
                batch = db.batch()
                count = 0
    
    # Commit final dos itens restantes
    if count > 0:
        batch.commit()

    msg = f"Sucesso! {total_added} documentos importados distribuídos em {len(full_data)} coleções."
    print(msg)
    flash(msg, "success")
    return redirect(url_for('index'))


if __name__ == '__main__':
    app.run(debug=True)