from django.shortcuts import render, redirect
from django.db import models
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from editor.models import Homograph, SkippedHomograph

@login_required
def index(request):
    if request.method == 'POST':
        action = request.POST.get('action')
        ids = request.POST.getlist('ids')
        
        if action == 'skip':
            for item_id in ids:
                try:
                    item_id = int(item_id)
                    item = Homograph.objects.get(id=item_id, assigned_to=request.user)
                    # Log skipped item
                    SkippedHomograph.objects.get_or_create(user=request.user, homograph=item)
                    item.assigned_to = None
                    item.save()
                except (ValueError, Homograph.DoesNotExist):
                    continue
            return redirect('index')
            
        for item_id in ids:
            try:
                item_id = int(item_id)
                # Secure query: only update items assigned to the current user
                item = Homograph.objects.get(id=item_id, assigned_to=request.user)
            except (ValueError, Homograph.DoesNotExist):
                continue
            
            definition = request.POST.get(f'definition_{item_id}', '').strip()
            priority_val = request.POST.get(f'priority_{item_id}')
            try:
                priority = int(priority_val) if priority_val is not None and priority_val != '' else None
            except ValueError:
                priority = None
            
            # Backend validation: description and priority are required
            if not definition or priority not in [0, 1, 2, 3]:
                continue
                
            item.definition = definition
            item.priority = priority
            item.word_unstressed = item.word.replace('\u0301', '')
            item.save()
            
        return redirect('index')
        
    # GET request: fetch all homographs assigned to the current user
    assigned_items = list(Homograph.objects.filter(assigned_to=request.user).order_by('id'))
    
    # Group items by their unstressed word in Python
    groups = {}
    for item in assigned_items:
        unstressed = item.word.replace('\u0301', '')
        if unstressed not in groups:
            groups[unstressed] = {
                'items': [],
                'is_processed': True
            }
        groups[unstressed]['items'].append(item)
        if not item.word_unstressed:
            groups[unstressed]['is_processed'] = False
            
    total_assigned_groups = len(groups)
    processed_groups_count = sum(1 for g in groups.values() if g['is_processed'])
    
    # Find the first unprocessed group
    first_unprocessed_unstressed = None
    group_items = []
    for unstressed, g in groups.items():
        if not g['is_processed']:
            first_unprocessed_unstressed = unstressed
            group_items = g['items']
            break
            
    # Prepare initial default definitions for textareas
    for item in group_items:
        item.prefilled_definition = item.default_definition
        
    # Calculate progress percentage
    if total_assigned_groups > 0:
        progress_percentage = int((processed_groups_count / total_assigned_groups) * 100)
    else:
        progress_percentage = 0
        
    # Check if there are other unassigned, unprocessed homographs available (excluding skipped ones)
    skipped_ids = SkippedHomograph.objects.filter(user=request.user).values_list('homograph_id', flat=True)
    unassigned_exists = Homograph.objects.filter(
        (models.Q(word_unstressed__isnull=True) | models.Q(word_unstressed='')),
        assigned_to__isnull=True
    ).exclude(id__in=skipped_ids).exists()
    
    # We show the assignment dialog if the user has no unprocessed assigned items left, AND there are unassigned items available in the database.
    if first_unprocessed_unstressed:
        show_assignment_dialog = False
    else:
        show_assignment_dialog = unassigned_exists

    context = {
        'group_items': group_items,
        'unstressed_word': first_unprocessed_unstressed,
        'total_assigned': total_assigned_groups,
        'processed_count': processed_groups_count,
        'progress_percentage': progress_percentage,
        'show_assignment_dialog': show_assignment_dialog,
    }
    return render(request, 'editor/index.html', context)


@login_required
@require_POST
def assign_batch(request):
    try:
        count = int(request.POST.get('count', 0))
    except ValueError:
        count = 0
        
    if count <= 0:
        return redirect('index')
        
    # Find unassigned and unprocessed items in the database (excluding skipped ones)
    skipped_ids = SkippedHomograph.objects.filter(user=request.user).values_list('homograph_id', flat=True)
    unassigned_items = Homograph.objects.filter(
        (models.Q(word_unstressed__isnull=True) | models.Q(word_unstressed='')),
        assigned_to__isnull=True
    ).exclude(id__in=skipped_ids).order_by('id')
    
    # Collect up to N distinct unstressed words
    assigned_unstressed_words = []
    seen = set()
    for item in unassigned_items:
        unstressed = item.word.replace('\u0301', '')
        if unstressed not in seen:
            seen.add(unstressed)
            assigned_unstressed_words.append(unstressed)
            if len(assigned_unstressed_words) >= count:
                break
                
    if assigned_unstressed_words:
        from django.db import connection
        with connection.cursor() as cursor:
            placeholders = ', '.join(['%s'] * len(assigned_unstressed_words))
            # Secure parameterized update query
            cursor.execute(
                f"UPDATE homographs SET assigned_to_id = %s WHERE (word_unstressed IS NULL OR word_unstressed = '') AND replace(word, char(769), '') IN ({placeholders})",
                [request.user.id] + assigned_unstressed_words
            )
            
    return redirect('index')


