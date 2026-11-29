import pytest
from app.services.document_extractor import extract_text, ExtractionResult
from app.services.gemini_classifier import ClassificationRequest, ClassificationResponse, GeminiClassifier
from unittest.mock import Mock, patch
import os


class TestDocumentExtractor:
    """Tests for document text extraction"""
    
    def test_extract_text_from_pdf_success(self, tmp_path):
        """Test successful PDF text extraction"""
        # Create a simple test PDF
        import fitz
        doc = fitz.open()
        page = doc.new_page()
        page.insert_text((50, 50), "Test PDF content for extraction")
        test_pdf_path = os.path.join(tmp_path, "test.pdf")
        doc.save(test_pdf_path)
        doc.close()
        
        result = extract_text(test_pdf_path, "application/pdf")
        
        assert result.success is True
        assert "Test PDF content" in result.text
        assert result.error_message is None
    
    def test_extract_text_from_docx_success(self, tmp_path):
        """Test successful DOCX text extraction"""
        from docx import Document
        doc = Document()
        doc.add_paragraph("Test DOCX content for extraction")
        test_docx_path = os.path.join(tmp_path, "test.docx")
        doc.save(test_docx_path)
        
        result = extract_text(test_docx_path, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        
        assert result.success is True
        assert "Test DOCX content" in result.text
        assert result.error_message is None
    
    def test_extract_text_file_not_found(self):
        """Test extraction with non-existent file"""
        result = extract_text("/nonexistent/file.pdf", "application/pdf")
        
        assert result.success is False
        assert "File not found" in result.error_message
    
    def test_extract_text_unsupported_type(self):
        """Test extraction with unsupported file type"""
        result = extract_text("/some/file.txt", "text/plain")
        
        assert result.success is False
        assert "Unsupported file type" in result.error_message


class TestGeminiClassifier:
    """Tests for Gemini classification service"""
    
    def test_classification_request_validation(self):
        """Test ClassificationRequest validation"""
        request = ClassificationRequest(
            document_text="Test document",
            modules=[{"id": 1, "name": "Module 1"}],
            allowed_document_types=["cours", "TD"]
        )
        
        assert request.document_text == "Test document"
        assert len(request.modules) == 1
    
    def test_classification_response_validation(self):
        """Test ClassificationResponse validation"""
        response = ClassificationResponse(
            suggested_title="Test Document",
            document_type="cours",
            suggested_module_id=1,
            suggested_module_name="Module 1",
            description="Test description",
            topics=["topic1", "topic2"],
            confidence=0.85,
            reasoning="Test reasoning",
            requires_review=False
        )
        
        assert response.confidence == 0.85
        assert response.document_type == "cours"
    
    def test_classification_response_invalid_type(self):
        """Test ClassificationResponse validates document type"""
        response = ClassificationResponse(
            suggested_title="Test",
            document_type="invalid_type",
            suggested_module_id=None,
            suggested_module_name=None,
            description="Test",
            topics=[],
            confidence=0.5,
            reasoning="Test",
            requires_review=True
        )
        
        # Should default to "autre" for invalid types
        assert response.document_type == "autre"
    
    def test_classifier_disabled_without_api_key(self, monkeypatch):
        """Test classifier is disabled without API key"""
        from app.config import settings
        monkeypatch.setattr(settings, 'gemini_api_key', '')
        
        classifier = GeminiClassifier()
        assert classifier.is_enabled() is False
    
    @patch('app.services.gemini_classifier.genai.Client')
    def test_classify_with_mock_response(self, mock_client):
        """Test classification with mocked Gemini response"""
        from app.config import settings
        from unittest.mock import MagicMock
        
        # Mock settings
        with patch.object(settings, 'gemini_api_key', 'test-key'):
            with patch.object(settings, 'gemini_model', 'gemini-3.8-flash'):
                classifier = GeminiClassifier()
                
                # Mock the Gemini response
                mock_response = MagicMock()
                mock_response.text = '''{
                    "suggested_title": "Machine Learning Basics",
                    "document_type": "cours",
                    "suggested_module_id": 1,
                    "suggested_module_name": "Machine Learning",
                    "description": "Introduction to ML concepts",
                    "topics": ["classification", "regression"],
                    "confidence": 0.9,
                    "reasoning": "Document clearly covers ML fundamentals",
                    "requires_review": false
                }'''
                
                mock_client_instance = MagicMock()
                mock_client_instance.models.generate_content.return_value = mock_response
                mock_client.return_value = mock_client_instance
                
                # Replace classifier's client
                classifier.client = mock_client_instance
                
                request = ClassificationRequest(
                    document_text="This document covers machine learning basics",
                    modules=[{"id": 1, "name": "Machine Learning", "code": "ML101", "description": "ML course"}],
                    allowed_document_types=["cours", "TD", "TP"]
                )
                
                result = classifier.classify(request)
                
                assert result is not None
                assert result.suggested_title == "Machine Learning Basics"
                assert result.document_type == "cours"
                assert result.suggested_module_id == 1
                assert result.confidence == 0.9
    
    @patch('app.services.gemini_classifier.genai.Client')
    def test_classify_invalid_module_id(self, mock_client):
        """Test classification handles invalid module ID"""
        from app.config import settings
        from unittest.mock import MagicMock
        
        with patch.object(settings, 'gemini_api_key', 'test-key'):
            with patch.object(settings, 'gemini_model', 'gemini-3.8-flash'):
                classifier = GeminiClassifier()
                
                # Mock response with invalid module ID
                mock_response = MagicMock()
                mock_response.text = '''{
                    "suggested_title": "Test",
                    "document_type": "cours",
                    "suggested_module_id": 999,
                    "suggested_module_name": "Invalid Module",
                    "description": "Test",
                    "topics": [],
                    "confidence": 0.8,
                    "reasoning": "Test",
                    "requires_review": false
                }'''
                
                mock_client_instance = MagicMock()
                mock_client_instance.models.generate_content.return_value = mock_response
                mock_client.return_value = mock_client_instance
                
                classifier.client = mock_client_instance
                
                request = ClassificationRequest(
                    document_text="Test content",
                    modules=[{"id": 1, "name": "Valid Module"}],
                    allowed_document_types=["cours"]
                )
                
                result = classifier.classify(request)
                
                # Should null out invalid module ID
                assert result.suggested_module_id is None
                assert result.requires_review is True
