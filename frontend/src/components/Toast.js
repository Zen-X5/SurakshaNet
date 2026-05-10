import React from 'react';
import { AlertCircle, CheckCircle, AlertTriangle, Info, X } from 'lucide-react';
import './Toast.css';

const Toast = ({ notification, onRemove }) => {
  const typeIcons = {
    success: <CheckCircle className="w-5 h-5" />,
    error: <AlertCircle className="w-5 h-5" />,
    warning: <AlertTriangle className="w-5 h-5" />,
    info: <Info className="w-5 h-5" />,
    incident: <AlertTriangle className="w-5 h-5" />,
  };

  const typeColors = {
    success: 'bg-green-500',
    error: 'bg-red-500',
    warning: 'bg-yellow-500',
    info: 'bg-blue-500',
    incident: 'bg-red-600',
  };

  return (
    <div className={`toast toast-${notification.type} ${typeColors[notification.type]}`}>
      <div className="flex items-center gap-3 flex-1">
        <div className="flex-shrink-0">
          {typeIcons[notification.type]}
        </div>
        <div className="flex-1">
          <p className="text-sm font-medium">{notification.message}</p>
        </div>
      </div>
      <button
        onClick={() => onRemove(notification.id)}
        className="flex-shrink-0 ml-2 text-white hover:opacity-75"
      >
        <X className="w-4 h-4" />
      </button>
    </div>
  );
};

export const ToastContainer = ({ notifications, onRemove }) => {
  return (
    <div className="toast-container">
      {notifications.map(notification => (
        <Toast
          key={notification.id}
          notification={notification}
          onRemove={onRemove}
        />
      ))}
    </div>
  );
};
