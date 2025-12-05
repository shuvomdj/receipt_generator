from flask import Flask, render_template, request, send_file, jsonify, flash
from flask_wtf import FlaskForm
from wtforms import StringField, IntegerField, FieldList, FormField, SubmitField
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.colors import HexColor
from datetime import datetime
import io
import json

app = Flask(__name__)
app.config['SECRET_KEY'] = 'sara-origin-receipt-2024'

# ============================================================================
# CONFIGURATION
# ============================================================================
with open('districts.txt', 'r', encoding='utf-8') as f:
    BANGLADESH_DISTRICTS_AREAS = json.load(f)

COMPANY = {
    'name': 'Sara Origin',
    'address': 'Dhanmondi, Dhaka - 1209',
    'phone': '01762-555555',
    'email': 'saraorigin@gmail.com'
}

# Layout constants optimized for single-page fit
LAYOUT = {
    'left_margin': 40,
    'right_margin': 555,
    'line_height': 16,      # Slightly reduced for better fit
    'section_spacing': 20,
    'border_padding': 20,
    'max_products': 8,      # Maximum products per receipt
}

# ============================================================================
# FORM CLASSES
# ============================================================================
class ProductForm(FlaskForm):
    product_name = StringField('Product')
    color = StringField('Color')
    size = StringField('Size')
    quantity = IntegerField('Qty')
    unit_price = IntegerField('Price')
    discount_percentage = IntegerField('Disc (%)')

class ReceiptForm(FlaskForm):
    customer_name = StringField('Customer Name')
    customer_address = StringField('Address')
    customer_postal_code = StringField('Postal Code')
    customer_city = StringField('City')
    customer_area = StringField('Area')
    customer_contact = StringField('Contact No')
    products = FieldList(FormField(ProductForm), min_entries=1)
    submit = SubmitField('Generate Receipt')

# ============================================================================
# PDF GENERATION - FIXED SINGLE-PAGE VERSION
# ============================================================================
def create_polished_pdf(customer, products):
    """Generate professional single-page receipt"""
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    
    # Color scheme
    COLORS = {
        'primary': HexColor('#1a365d'),
        'accent': HexColor('#e53e3e'),
        'text': HexColor('#2d3748'),
        'border': HexColor('#e2e8f0'),
        'light_bg': HexColor('#f9fafb'),
        'success': HexColor('#38a169'),
    }
    
    # Calculate totals
    subtotal = sum(p['quantity'] * p['unit_price'] for p in products)
    total_discount = sum((p['quantity'] * p['unit_price'] * p['discount_percentage'] / 100) for p in products)
    grand_total = subtotal - total_discount
    total_quantity = sum(p['quantity'] for p in products)
    
    # Draw Customer (top) and Office (bottom) copies
    for copy_index, copy_name in enumerate(['Customer Copy', 'Office Copy']):
        half_height = height / 2
        y_offset = half_height if copy_index == 0 else 0
        
        # Background tint for Office copy
        if copy_index == 1:
            c.setFillColor(COLORS['light_bg'])
            c.rect(0, 0, width, half_height, stroke=0, fill=1)
        
        # Outer border
        c.setStrokeColor(COLORS['border'])
        c.setLineWidth(1)
        c.rect(
            LAYOUT['left_margin'], 
            y_offset + LAYOUT['border_padding'], 
            LAYOUT['right_margin'] - LAYOUT['left_margin'], 
            half_height - (LAYOUT['border_padding'] * 2), 
            stroke=1, 
            fill=0
        )
        
        # ===== HEADER =====
        header_y = y_offset + half_height - LAYOUT['border_padding'] - 5
        
        # Logo
        logo_size = 45
        c.setStrokeColor(COLORS['primary'])
        c.rect(LAYOUT['left_margin'] + 15, header_y - logo_size, logo_size, logo_size, stroke=1, fill=0)
        c.setFont("Helvetica-Bold", 8)
        c.setFillColor(COLORS['primary'])
        c.drawCentredString(LAYOUT['left_margin'] + 15 + logo_size/2, header_y - logo_size/2, "LOGO")
        
        # Company info
        c.setFont("Helvetica-Bold", 20)
        c.setFillColor(COLORS['primary'])
        c.drawCentredString(width/2, header_y - 25, COMPANY['name'])
        
        c.setFont("Helvetica", 10)
        c.setFillColor(COLORS['text'])
        c.drawCentredString(width/2, header_y - 40, COMPANY['address'])
        c.drawCentredString(width/2, header_y - 55, f"Phone: {COMPANY['phone']} | {COMPANY['email']}")
        
        # Receipt metadata
        c.setFont("Helvetica", 9)
        receipt_no = datetime.now().strftime('%Y%m%d%H%M%S')
        c.drawString(LAYOUT['right_margin'] - 100, header_y - 15, f"No: {receipt_no}")
        c.setFont("Helvetica-Bold", 9)
        c.setFillColor(COLORS['accent'])
        c.drawString(LAYOUT['right_margin'] - 100, header_y - 35, f"** {copy_name} **")
        
        # ===== DATE/TIME BAR =====
        date_bar_y = header_y - 75
        c.setFillColor(HexColor('#f1f5f9'))
        c.rect(LAYOUT['left_margin'] + 15, date_bar_y - 15, width - 80, 20, stroke=0, fill=1)
        c.setStrokeColor(COLORS['border'])
        c.line(LAYOUT['left_margin'] + 15, date_bar_y - 15, LAYOUT['right_margin'] - 15, date_bar_y - 15)
        c.line(LAYOUT['left_margin'] + 15, date_bar_y + 5, LAYOUT['right_margin'] - 15, date_bar_y + 5)
        
        c.setFont("Helvetica", 9)
        c.setFillColor(COLORS['text'])
        c.drawString(LAYOUT['left_margin'] + 25, date_bar_y - 5, f"Date: {datetime.now().strftime('%B %d, %Y')}")
        c.drawString(width/2 - 30, date_bar_y - 5, f"Time: {datetime.now().strftime('%I:%M %p')}")
        
        # ===== CUSTOMER INFORMATION =====
        cust_y = date_bar_y - LAYOUT['section_spacing'] - 20
        
        details = [
            ("Name:", customer['name']),
            ("Contact:", customer['contact']),
            ("Address:", customer['address']),
        ]
        if customer.get('postal_code'):
            details.append(("Postal:", customer['postal_code']))
        details.append(("City/Area:", f"{customer.get('city', '')}, {customer.get('area', '')}"))
        
        # Info box
        box_height = (len(details) * LAYOUT['line_height']) + 25
        c.setFillColor(HexColor('#f8fafc'))
        c.rect(LAYOUT['left_margin'] + 15, cust_y - box_height, width - 80, box_height, stroke=0, fill=1)
        c.setStrokeColor(COLORS['border'])
        c.rect(LAYOUT['left_margin'] + 15, cust_y - box_height, width - 80, box_height, stroke=1, fill=0)
        
        c.setFont("Helvetica-Bold", 10)
        c.setFillColor(COLORS['primary'])
        c.drawString(LAYOUT['left_margin'] + 20, cust_y - 5, "CUSTOMER INFORMATION")
        
        # Details
        c.setFont("Helvetica", 9)
        c.setFillColor(COLORS['text'])
        for i, (label, value) in enumerate(details):
            line_y = cust_y - 25 - (i * LAYOUT['line_height'])
            c.setFont("Helvetica-Bold", 9)
            c.drawString(LAYOUT['left_margin'] + 25, line_y, label)
            c.setFont("Helvetica", 9)
            c.drawString(LAYOUT['left_margin'] + 80, line_y, value)
        
        # ===== PRODUCTS TABLE =====
        table_y = cust_y - box_height - LAYOUT['section_spacing']
        
        # Table header
        c.setFillColor(COLORS['primary'])
        c.rect(LAYOUT['left_margin'] + 15, table_y - 18, width - 80, 20, stroke=0, fill=1)
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 8)
        
        headers = ["SL", "Product", "Color", "Size", "Qty", "Price", "Disc (%)", "Final"]
        x_positions = [25, 48, 148, 180, 215, 245, 290, 350]
        
        for header, x in zip(headers, x_positions):
            c.drawString(LAYOUT['left_margin'] + x, table_y - 5, header)
        
        table_y -= 18
        
        # Table rows
        c.setFont("Helvetica", 8)
        for i, p in enumerate(products, 1):
            c.setStrokeColor(COLORS['border'])
            c.line(LAYOUT['left_margin'] + 15, table_y, LAYOUT['right_margin'] - 15, table_y)
            
            if i % 2 == 0:
                c.setFillColor(HexColor('#f9fafb'))
                c.rect(LAYOUT['left_margin'] + 15, table_y - 15, width - 80, 16, stroke=0, fill=1)
            
            c.setFillColor(COLORS['text'])
            qty_price = p['quantity'] * p['unit_price']
            discount_amount = qty_price * p['discount_percentage'] / 100
            final_price = qty_price - discount_amount
            
            row_data = [
                (str(i), LAYOUT['left_margin'] + 25),
                (p['product_name'][:20], LAYOUT['left_margin'] + 48),
                (p['color'][:8] if p['color'] else '-', LAYOUT['left_margin'] + 148),
                (p['size'][:5] if p['size'] else '-', LAYOUT['left_margin'] + 180),
                (str(p['quantity']), LAYOUT['left_margin'] + 215),
                (f"৳{p['unit_price']:,}", LAYOUT['left_margin'] + 245),
                (f"{p['discount_percentage']}%", LAYOUT['left_margin'] + 290),
                (f"৳{final_price:,.0f}", LAYOUT['left_margin'] + 350),
            ]
            
            for text, x in row_data:
                c.drawString(x, table_y - 12, text)
            
            table_y -= 16
        
        # Bottom table border
        c.setStrokeColor(COLORS['border'])
        c.line(LAYOUT['left_margin'] + 15, table_y, LAYOUT['right_margin'] - 15, table_y)
        
        # ===== SUMMARY =====
        summary_y = table_y - LAYOUT['section_spacing']
        
        summary_width = 190
        c.setFillColor(HexColor('#f7fafc'))
        c.rect(LAYOUT['right_margin'] - summary_width - 15, summary_y - 35, summary_width, 30, stroke=0, fill=1)
        c.setStrokeColor(HexColor('#cbd5e0'))
        c.rect(LAYOUT['right_margin'] - summary_width - 15, summary_y - 35, summary_width, 30, stroke=1, fill=0)
        
        c.setFont("Helvetica", 8)
        c.setFillColor(COLORS['text'])
        c.drawString(LAYOUT['right_margin'] - summary_width + 5, summary_y - 15, f"Items: {len(products)}")
        c.drawString(LAYOUT['right_margin'] - summary_width + 55, summary_y - 15, f"Qty: {total_quantity}")
        c.drawString(LAYOUT['right_margin'] - summary_width + 105, summary_y - 15, f"Subtotal: ৳{subtotal:,}")
        
        # Total box
        c.setFillColor(COLORS['primary'])
        c.rect(LAYOUT['right_margin'] - summary_width - 15, summary_y - 55, summary_width, 20, stroke=0, fill=1)
        c.setFont("Helvetica-Bold", 9)
        c.setFillColor(colors.white)
        c.drawString(LAYOUT['right_margin'] - summary_width + 5, summary_y - 45, "TOTAL:")
        c.drawString(LAYOUT['right_margin'] - summary_width + 80, summary_y - 45, f"৳{grand_total:,.0f}")
        
        # Savings
        if total_discount > 0:
            c.setFont("Helvetica", 8)
            c.setFillColor(COLORS['success'])
            c.drawString(LAYOUT['right_margin'] - summary_width - 15, summary_y - 70, f"You Saved: ৳{total_discount:,.0f}")
        
        # ===== SIGNATURES =====
        sig_y = y_offset + 65
        
        c.setStrokeColor(HexColor('#9ca3af'))
        c.setLineWidth(1)
        c.line(LAYOUT['left_margin'] + 20, sig_y + 20, LAYOUT['left_margin'] + 150, sig_y + 20)
        c.line(LAYOUT['right_margin'] - 140, sig_y + 20, LAYOUT['right_margin'] - 30, sig_y + 20)
        
        c.setFont("Helvetica-Oblique", 9)
        c.setFillColor(HexColor('#4b5563'))
        c.drawString(LAYOUT['left_margin'] + 25, sig_y, "Customer Signature")
        c.drawString(LAYOUT['right_margin'] - 135, sig_y, "Authorized Signature")
        
        # ===== FOOTER =====
        footer_y = y_offset + 30
        c.setFont("Helvetica", 7)
        c.setFillColor(HexColor('#6b7280'))
        c.drawCentredString(width/2, footer_y, "This receipt is valid for warranty claims and returns. Please keep it safe.")
        
        # ===== CUT LINE =====
        if copy_index == 0:
            cut_y = y_offset
            c.setStrokeColor(HexColor('#d1d5db'))
            c.setLineWidth(0.8)
            c.setDash(4, 4)
            c.line(60, cut_y, width - 60, cut_y)
            
            c.setDash()
            c.setFont("Helvetica-Bold", 7)
            c.setFillColor(COLORS['accent'])
            c.drawCentredString(width/2, cut_y - 12, "✂️ CUT HERE ✂️")
    
    c.save()
    buffer.seek(0)
    return buffer

# ============================================================================
# ROUTES
# ============================================================================
@app.route('/', methods=['GET', 'POST'])
def index():
    form = ReceiptForm()
    
    if request.method == 'POST':
        # Enforce product limit
        product_count = 0
        while request.form.get(f'products-{product_count}-product_name'):
            product_count += 1
        
        if product_count > LAYOUT['max_products']:
            flash(f"⚠️ Maximum {LAYOUT['max_products']} products allowed per receipt", "error")
            return render_template('receipt_form.html', form=form, districts=BANGLADESH_DISTRICTS_AREAS, COMPANY=COMPANY)
        
        # Extract customer data
        customer = {
            'name': request.form.get('customer_name', '').strip(),
            'address': request.form.get('customer_address', '').strip(),
            'postal_code': request.form.get('customer_postal_code', '').strip(),
            'city': request.form.get('customer_city', '').strip(),
            'area': request.form.get('customer_area', '').strip(),
            'contact': request.form.get('customer_contact', '').strip()
        }
        
        if not all([customer['name'], customer['address'], customer['contact']]):
            flash("⚠️ Please fill in all required fields: Name, Address, and Contact", "error")
            return render_template('receipt_form.html', form=form, districts=BANGLADESH_DISTRICTS_AREAS, COMPANY=COMPANY)
        
        # Extract products
        products = []
        i = 0
        while True:
            product_name = request.form.get(f'products-{i}-product_name')
            if not product_name:
                break
            
            try:
                qty = int(request.form.get(f'products-{i}-quantity', 0))
                price = int(request.form.get(f'products-{i}-unit_price', 0))
                discount = int(request.form.get(f'products-{i}-discount_percentage', 0))
                
                if product_name and qty > 0 and price > 0:
                    products.append({
                        'product_name': product_name,
                        'color': request.form.get(f'products-{i}-color', ''),
                        'size': request.form.get(f'products-{i}-size', ''),
                        'quantity': qty,
                        'unit_price': price,
                        'discount_percentage': discount
                    })
            except (ValueError, TypeError):
                flash("⚠️ Please enter valid numbers for quantity, price, and discount", "error")
                return render_template('receipt_form.html', form=form, districts=BANGLADESH_DISTRICTS_AREAS, COMPANY=COMPANY)
            
            i += 1
        
        if not products:
            flash("⚠️ Please add at least one product", "error")
            return render_template('receipt_form.html', form=form, districts=BANGLADESH_DISTRICTS_AREAS, COMPANY=COMPANY)
        
        # Generate PDF
        try:
            pdf_buffer = create_polished_pdf(customer, products)
            filename = f"receipt_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
            
            return send_file(
                pdf_buffer,
                as_attachment=True,
                download_name=filename,
                mimetype='application/pdf'
            )
        except Exception as e:
            flash(f"❌ PDF Generation Error: {str(e)}", "error")
            return render_template('receipt_form.html', form=form, districts=BANGLADESH_DISTRICTS_AREAS, COMPANY=COMPANY)
    
    return render_template('receipt_form.html', form=form, districts=BANGLADESH_DISTRICTS_AREAS, COMPANY=COMPANY)

@app.route('/get_areas/<district>')
def get_areas(district):
    areas = BANGLADESH_DISTRICTS_AREAS.get(district, [])
    return jsonify(areas)

if __name__ == '__main__':
    app.run(debug=True, port=5000)