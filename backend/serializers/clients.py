def client_json(client):
    return {
        'client_id': str(client.client_id),
        'name': client.name,
        'service_url': client.service_url,
        'redirect_uris': client.redirect_uris,
        'is_active': client.is_active,
        'has_signing_key': bool(client.signing_key_pem),
        'signing_cert_pem': client.signing_cert_pem,
        'created_at': client.created_at.isoformat(),
        'updated_at': client.updated_at.isoformat(),
    }


def page_json(page, serialize):
    return {
        'count': page.paginator.count,
        'page': page.number,
        'pages': page.paginator.num_pages,
        'results': [serialize(obj) for obj in page.object_list],
    }
