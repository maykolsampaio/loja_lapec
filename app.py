from flask import Flask, session, redirect, url_for, request, render_template, make_response, flash, get_flashed_messages
import os
import json
import firebase_admin
from firebase_admin import credentials
from firebase_admin import firestore

SERVICE_ACCOUNT_PATH = "firebase.json"
SEED_PATH = "dados.json"

# Use a service account.
cred = credentials.Certificate(SERVICE_ACCOUNT_PATH)

app = firebase_admin.initialize_app(cred)

db = firestore.client()

app = Flask(__name__)
# Chave secreta obrigatória para sessões seguras
# Deve ser aleatória e mantida em segredo (gerada por secrets.token_hex() por exemplo)
app.secret_key = os.urandom(24) # Usamos urandom para simular uma chave secreta forte

def load_products():
    filepath = os.path.join(os.path.dirname(__file__), 'static', 'dados.json')
    with open(filepath, 'r', encoding='utf-8') as f:
        data = json.load(f)
    # New JSON structure: access 'products' list and map by ID
    products_list = data.get('products', [])
    inventory_list = data.get('inventory', [])
    
    # Create inventory map: productId -> quantity
    # Note: productId in inventory is likely string, matching product['id'] string or int handling
    inventory_map = {}
    for item in inventory_list:
        p_id = item.get('productId')
        qty = item.get('quantity', 0)
        if p_id is not None:
             inventory_map[str(p_id)] = qty
             
    products_dict = {}
    for p in products_list:
        if 'id' in p:
            p_id_int = int(p['id'])
            # Add quantity from inventory, matching by string ID usually found in JSON
            p['quantity'] = inventory_map.get(str(p['id']), 0)
            
            # Map new thumbnail structure to legacy 'image' key for templates
            if 'thumbnail' in p and 'url' in p['thumbnail']:
                p['image'] = p['thumbnail']['url']
            elif 'images' in p and len(p['images']) > 0:
                 # Fallback for old structure just in case
                p['image'] = p['images'][0]['url']
            else:
                p['image'] = 'https://placehold.co/300x300?text=No+Image'

            products_dict[p_id_int] = p
            
    return products_dict

PRODUCTS = load_products()

# --- Rota de Configurações (Idioma e Tema) ---
@app.route('/settings/language/<lang>')
def set_language(lang):
    # Armazena o idioma na sessão para fácil acesso
    session['language'] = lang
    flash("Idioma atualizado com sucesso.", 'info')
    return redirect(url_for('index'))

@app.route('/settings/theme/<theme>')
def set_theme(theme):
    # Configura o tema e o armazena em um cookie (Make Response é necessário para configurar cookies)
    response = make_response(redirect(url_for('index')))
    
    # max_age é o tempo de expiração do cookie em segundos (ex: 30 dias)
    # Cookies são utilizados aqui para persistir dados de preferência do cliente [1, 2]
    response.set_cookie('theme', theme, max_age=30*24*60*60)
    flash("Tema atualizado com sucesso.", 'info')
    return response

# --- Rotas Principais ---
@app.route('/')
def index():
    # Obtém o tema do cookie, se existir, senão usa 'light' como padrão
    theme = request.cookies.get('theme', 'dark') # Acesso aos cookies diretamente via request.cookies [1]
    
    # Obtém o idioma da sessão, se existir, senão usa 'pt' como padrão
    lang = session.get('language', 'pt')

    # Exibe a página inicial com os produtos, passando as preferências
    return render_template('index.html', products=PRODUCTS, current_theme=theme, current_lang=lang)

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
    product = PRODUCTS.get(product_id)
    if product:
        session['cart'][product_id] = session['cart'].get(product_id, 0) + quantity
        flash(f'{quantity}x {product["name"]} adicionado(s) ao carrinho.', 'info')
    # Redireciona de volta para a página de onde veio (simulação)
    return redirect(url_for('index'))

@app.route('/cart')
def view_cart():
    cart_items = []
    total = 0
    cart = session.get('cart', {})
    
    for id, qty in cart.items():
        if id in PRODUCTS:
            item = PRODUCTS[id]
            subtotal = item['price'] * qty
            cart_items.append({'name': item['name'], 'qty': qty, 'price': item['price'], 'subtotal': subtotal, 'image': item.get('image')})
            total += subtotal
    
    # --- Simulação de Endereço/Pagamento (Cookies) ---
    # Recupera informações salvas nos cookies [1]
    shipping_address = request.cookies.get('shipping_address')
    payment_method = request.cookies.get('payment_method')

    return render_template('cart.html', cart_items=cart_items, total=total, 
                           shipping_address=shipping_address, payment_method=payment_method)

# --- Cadastro de Informações Sensíveis (Cookies) ---

@app.route('/save_details', methods=['POST'])
def save_details():
    shipping = request.form.get('shipping')
    payment = request.form.get('payment')
    
    # Cria a resposta antes de definir os cookies [2]
    response = make_response(redirect(url_for('view_cart')))
    
    # Define cookies (usando make_response e set_cookie) [2]
    response.set_cookie('shipping_address', shipping, max_age=3600) # Expira em 1 hora
    response.set_cookie('payment_method', payment, max_age=3600) # Expira em 1 hora

    flash('Endereço e método de pagamento salvos (via cookies).', 'success')
    return response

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