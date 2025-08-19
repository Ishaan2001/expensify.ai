import React, { useState, useRef, useEffect } from 'react';

interface Message {
  id: string;
  text: string;
  isUser: boolean;
  timestamp: Date;
}

interface ExpensesChatbotProps {
  className?: string;
}

const ExpensesChatbot: React.FC<ExpensesChatbotProps> = ({ className = '' }) => {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: '1',
      text: "Hi! I can help you analyze your expense data and answer questions about your spending patterns. Feel free to ask follow-up questions!\n\nTry asking me things like:\n• How much did I spend on food in the last 2 weeks?\n• Which months did I spend the most on travel?\n",
      isUser: false,
      timestamp: new Date()
    }
  ]);
  const [inputText, setInputText] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [sessionId] = useState(() => `session_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const handleSendMessage = async () => {
    if (!inputText.trim() || isLoading) return;

    const userMessage: Message = {
      id: Date.now().toString(),
      text: inputText.trim(),
      isUser: true,
      timestamp: new Date()
    };

    setMessages(prev => [...prev, userMessage]);
    setInputText('');
    setIsLoading(true);

    try {
      const response = await fetch('http://localhost:8000/api/chat-expenses', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ 
          query: userMessage.text,
          session_id: sessionId
        }),
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const result = await response.json();
      
      const botMessage: Message = {
        id: (Date.now() + 1).toString(),
        text: result.response || 'Sorry, I couldn\'t process your request.',
        isUser: false,
        timestamp: new Date()
      };

      setMessages(prev => [...prev, botMessage]);
    } catch (error) {
      console.error('Chat error:', error);
      const errorMessage: Message = {
        id: (Date.now() + 1).toString(),
        text: 'Sorry, I\'m having trouble connecting to the server. Please try again.',
        isUser: false,
        timestamp: new Date()
      };
      setMessages(prev => [...prev, errorMessage]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSendMessage();
    }
  };

  const handleClearChat = async () => {
    try {
      await fetch(`http://localhost:8000/api/chat-expenses/${sessionId}`, {
        method: 'DELETE',
      });
    } catch (error) {
      console.error('Error clearing chat session:', error);
    }
    
    // Reset local messages
    setMessages([
      {
        id: '1',
        text: "Hi! I can help you analyze your expense data and answer questions about your spending patterns. Feel free to ask follow-up questions!\n\nTry asking me things like:\n• How much did I spend on food in the last 2 weeks?\n• Which months did I spend the most on travel?\n",
        isUser: false,
        timestamp: new Date()
      }
    ]);
  };

  return (
    <div className={`bg-neutral-900 rounded-lg shadow-lg ${className}`}>
      <div className="p-4 border-b border-neutral-700 flex justify-between items-center">
        <div>
          <h3 className="text-lg font-bold text-neutral-200">💬 Expenses Chat Assistant</h3>
          <p className="text-xs text-neutral-400 mt-1">Ask me anything about your spending patterns and history</p>
        </div>
        <button
          onClick={handleClearChat}
          className="text-xs text-neutral-500 hover:text-neutral-300 bg-neutral-800 hover:bg-neutral-700 px-2 py-1 rounded transition-colors"
          title="Clear conversation"
        >
          Clear Chat
        </button>
      </div>
      
      {/* Messages Container */}
      <div className="h-80 overflow-y-auto p-4 space-y-3">
        {messages.map((message) => (
          <div
            key={message.id}
            className={`flex ${message.isUser ? 'justify-end' : 'justify-start'}`}
          >
            <div
              className={`max-w-[80%] p-3 rounded-lg ${
                message.isUser
                  ? 'bg-orange-500 text-white'
                  : 'bg-neutral-800 text-neutral-200 border border-neutral-700'
              }`}
            >
              <div className="text-sm whitespace-pre-wrap">{message.text}</div>
              <div className={`text-xs mt-1 opacity-70 ${
                message.isUser ? 'text-orange-100' : 'text-neutral-500'
              }`}>
                {message.timestamp.toLocaleTimeString()}
              </div>
            </div>
          </div>
        ))}
        
        {isLoading && (
          <div className="flex justify-start">
            <div className="bg-neutral-800 text-neutral-200 border border-neutral-700 p-3 rounded-lg">
              <div className="flex items-center space-x-2">
                <div className="flex space-x-1">
                  <div className="w-2 h-2 bg-neutral-400 rounded-full animate-pulse"></div>
                  <div className="w-2 h-2 bg-neutral-400 rounded-full animate-pulse" style={{animationDelay: '0.1s'}}></div>
                  <div className="w-2 h-2 bg-neutral-400 rounded-full animate-pulse" style={{animationDelay: '0.2s'}}></div>
                </div>
                <span className="text-sm">Analyzing your expenses...</span>
              </div>
            </div>
          </div>
        )}
        
        <div ref={messagesEndRef} />
      </div>
      
      {/* Input Container */}
      <div className="p-4 border-t border-neutral-700">
        <div className="flex space-x-2">
          <input
            type="text"
            value={inputText}
            onChange={(e) => setInputText(e.target.value)}
            onKeyPress={handleKeyPress}
            placeholder="Ask about your expenses... (e.g., 'How much did I spend on food last month?')"
            className="flex-1 bg-neutral-800 text-neutral-200 border border-neutral-600 rounded px-3 py-2 text-sm focus:outline-none focus:border-orange-500"
            disabled={isLoading}
          />
          <button
            onClick={handleSendMessage}
            disabled={!inputText.trim() || isLoading}
            className="bg-orange-500 hover:bg-orange-600 disabled:bg-neutral-600 disabled:text-neutral-400 text-white px-4 py-2 rounded text-sm font-medium transition-colors"
          >
            Send
          </button>
        </div>
      </div>
    </div>
  );
};

export default ExpensesChatbot;