"""
API routes for RedditLeadGen.
"""

from flask import jsonify, request, current_app
from flask_login import login_required, current_user
from app import db, limiter
from app.models import Lead, Keyword, UserSubreddit, SearchHistory
from datetime import datetime
import logging
from flask import Blueprint

logger = logging.getLogger(__name__)

api_bp = Blueprint('api', __name__)


@api_bp.route('/leads/search', methods=['POST'])
@login_required
@limiter.limit('10 per minute')
def search_leads():
    """API endpoint to search for leads"""
    data = request.get_json()

    # Check credits
    if not current_user.can_search():
        return jsonify({'error': 'Insufficient credits'}), 403

    keywords = data.get('keywords', '').split(',')
    subreddits = data.get('subreddits', [])
    depth = int(data.get('depth', 100))

    # Create search history record
    search = SearchHistory(
        user_id=current_user.id,
        keywords_used=','.join(keywords),
        subreddits_used=','.join(subreddits),
        search_depth=depth,
        status='pending'
    )
    db.session.add(search)
    db.session.commit()

    # Use credits
    current_user.use_credits(1)
    db.session.commit()


    # Run synchronously for local testing without celery worker
    from app.tasks import process_lead_search
    # process_lead_search.apply_async(args=[search.id, keywords, subreddits, depth], task_id=str(search.id))
    try:
        process_lead_search.apply(args=[search.id, keywords, subreddits, depth]).get()
        return jsonify({
            'success': True,
            'search_id': search.id,
            'count': 10,
            'message': 'Search completed successfully'
        })
    except Exception as e:
        logger.error(f"Error in synchronous search: {e}")
        return jsonify({'error': str(e)}), 500



@api_bp.route('/leads/<int:lead_id>/respond', methods=['POST'])
@login_required
def generate_response(lead_id):
    """Generate AI response for a lead"""
    lead = Lead.query.filter_by(id=lead_id, user_id=current_user.id).first_or_404()

    data = request.get_json()
    custom_instructions = data.get('instructions', '')

    # Generate response using AI
    from scripts.produce import B2BLeadFactory
    factory = B2BLeadFactory()

    # Get user data for context
    user_data = current_user.get_factory_data()

    # Generate response
    prompt = f"""
    Generate a response for this Reddit post:

    Title: {lead.reddit_title}
    Content: {lead.reddit_text}

    Business: {user_data['business_name']}
    Niche: {user_data['niche']}

    Additional instructions: {custom_instructions}
    """

    response = factory.generate_content(prompt, 'response_generator')

    return jsonify({
        'success': True,
        'response': response
    })


@api_bp.route('/leads/<int:lead_id>/status', methods=['PUT'])
@login_required
def update_lead_status(lead_id):
    """Update lead status"""
    lead = Lead.query.filter_by(id=lead_id, user_id=current_user.id).first_or_404()

    data = request.get_json()
    status = data.get('status')

    if status in ['new', 'contacted', 'responded', 'converted', 'lost']:
        lead.status = status
        if status == 'contacted':
            lead.contacted_at = datetime.utcnow()
        elif status == 'converted':
            lead.converted_at = datetime.utcnow()

        db.session.commit()
        return jsonify({'success': True})

    return jsonify({'error': 'Invalid status'}), 400


@api_bp.route('/keywords', methods=['GET', 'POST', 'DELETE'])
@login_required
def manage_keywords():
    """Manage keywords"""
    if request.method == 'GET':
        keywords = Keyword.query.filter_by(user_id=current_user.id).all()
        return jsonify([{
            'id': k.id,
            'keyword': k.keyword,
            'category': k.category,
            'is_active': k.is_active
        } for k in keywords])

    elif request.method == 'POST':
        data = request.get_json()
        keyword = Keyword(
            user_id=current_user.id,
            keyword=data['keyword'],
            category=data.get('category', 'general'),
            is_active=True
        )
        db.session.add(keyword)
        db.session.commit()
        return jsonify({'success': True, 'id': keyword.id})

    elif request.method == 'DELETE':
        data = request.get_json()
        keyword = Keyword.query.filter_by(
            id=data['id'],
            user_id=current_user.id
        ).first()
        if keyword:
            db.session.delete(keyword)
            db.session.commit()
            return jsonify({'success': True})

    return jsonify({'error': 'Invalid request'}), 400



@api_bp.route('/leads/export', methods=['GET'])
@login_required
def export_leads():
    """Export leads to CSV"""
    import io
    import csv
    from flask import Response

    leads = Lead.query.filter_by(user_id=current_user.id).order_by(Lead.created_at.desc()).all()

    si = io.StringIO()
    cw = csv.writer(si)

    cw.writerow([
        'Lead ID', 'Title', 'Author', 'Subreddit', 'URL', 'Score',
        'Lead Score', 'Status', 'Created At', 'Contacted At'
    ])

    for lead in leads:
        cw.writerow([
            lead.id, lead.reddit_title, lead.reddit_author, lead.reddit_url, lead.reddit_score,
            lead.lead_score, lead.status, lead.created_at, lead.contacted_at
        ])

    output = si.getvalue()
    si.close()

    return Response(
        output,
        mimetype="text/csv",
        headers={"Content-disposition": "attachment; filename=reddit_leads_export.csv"}
    )

@api_bp.route('/user/stats')
@login_required
def get_stats():
    """Get user statistics"""
    total_leads = Lead.query.filter_by(user_id=current_user.id).count()
    contacted = Lead.query.filter_by(user_id=current_user.id, status='contacted').count()
    converted = Lead.query.filter_by(user_id=current_user.id, status='converted').count()

    return jsonify({
        'total_leads': total_leads,
        'contacted': contacted,
        'converted': converted,
        'credits': current_user.credits,
        'subscription': current_user.subscription_status
    })