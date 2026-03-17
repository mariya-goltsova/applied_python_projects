from unittest.mock import patch, MagicMock


@patch("app.cache.redis_client")
def test_set_and_get_link(mock_redis):
    """set_link сохраняет URL, get_link его возвращает."""
    from app.cache import set_link, get_link

    mock_redis.get.return_value = "https://google.com"

    set_link("abc123", "https://google.com")
    mock_redis.setex.assert_called_once_with("link:abc123", 3600, "https://google.com")

    result = get_link("abc123")
    mock_redis.get.assert_called_once_with("link:abc123")
    assert result == "https://google.com"


@patch("app.cache.redis_client")
def test_delete_link(mock_redis):
    """delete_link удаляет ключ из Redis."""
    from app.cache import delete_link

    delete_link("abc123")
    mock_redis.delete.assert_called_once_with("link:abc123")


@patch("app.cache.redis_client")
def test_get_link_missing(mock_redis):
    """get_link возвращает None, если ключа нет."""
    from app.cache import get_link

    mock_redis.get.return_value = None

    result = get_link("nonexistent")
    assert result is None


@patch("app.cache.redis_client")
def test_set_link_ttl(mock_redis):
    """set_link устанавливает TTL 3600 секунд."""
    from app.cache import set_link

    set_link("key1", "https://example.com")
    args = mock_redis.setex.call_args[0]
    assert args[1] == 3600  # TTL


# увеличить покрытие кэш
@patch("app.cache.redis_client")                                                                                                  
def test_set_link_exception(mock_redis):                                                                                          
    """set_link не падает при ошибке Redis."""                                                                                    
    from app.cache import set_link                                                                                                
    mock_redis.setex.side_effect = Exception("connection error")                                                                  
    set_link("abc", "https://example.com")  # не должно бросить исключение                                                        
                                                                                                                                
                                                                                                                                
@patch("app.cache.redis_client")                                                                                                  
def test_get_link_exception(mock_redis):                                                                                          
    """get_link возвращает None при ошибке Redis."""
    from app.cache import get_link
    mock_redis.get.side_effect = Exception("connection error")
    result = get_link("abc")                                                                                                      
    assert result is None                                                                                                         
                                                                                                                                
                                                                                                                                
@patch("app.cache.redis_client")
def test_delete_link_exception(mock_redis):
    """delete_link не падает при ошибке Redis."""
    from app.cache import delete_link                                                                                             
    mock_redis.delete.side_effect = Exception("connection error")
    delete_link("abc")  # не должно бросить исключение